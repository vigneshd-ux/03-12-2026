"""Bounded agent loop with state tracking and JSON run persistence."""

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tool_registry import ERROR_STOP, FINAL_ANSWER_MARKER, MAX_ITERATIONS, execute_tool, tool_descriptions

LLMCaller = Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]]


def save_state(state: dict[str, Any], path: str | Path) -> None:
    """Write a finished agent state as readable JSON."""
    Path(path).write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_state(path: str | Path) -> dict[str, Any]:
    """Reload a saved agent state from JSON."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_agent(
    goal: str,
    llm_call: LLMCaller,
    max_iterations: int = MAX_ITERATIONS,
    token_budget: int = 1000,
) -> dict[str, Any]:
    """Run the agent and return its full state, including terminal status.

    The LLM adapter returns either {thought, final, tokens_used} or
    {thought, tool, arguments, tokens_used}. Token usage is expected from the
    provider response; the offline scripted LLM supplies a deterministic count.
    """
    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1")
    if token_budget < 0:
        raise ValueError("token_budget cannot be negative")

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": (
            "Work toward the user's goal one step at a time. Return an object "
            "with thought and either tool plus arguments, or final. Include "
            "tokens_used for this LLM response. Provide a Final Answer when done."
        )},
        {"role": "user", "content": goal},
    ]
    state: dict[str, Any] = {
        "goal": goal,
        "messages": messages,
        "steps": [],
        "tokens_used": 0,
        "status": "running",
    }
    schemas = tool_descriptions()

    for iteration in range(1, max_iterations + 1):
        started = time.perf_counter()
        try:
            response = llm_call(state["messages"], schemas)
            if not isinstance(response, dict) or not isinstance(response.get("thought"), str):
                raise ValueError("LLM response must be an object containing a thought string")
            call_tokens = response.get("tokens_used", 0)
            if not isinstance(call_tokens, int) or call_tokens < 0:
                raise ValueError("tokens_used must be a non-negative integer")
            state["tokens_used"] += call_tokens
            print(f"Step {iteration} Thought: {response['thought']}")

            if state["tokens_used"] > token_budget:
                state["status"] = "budget_exceeded"
                observation = f"Stopped: token budget exceeded ({state['tokens_used']} > {token_budget})."
                step = {"step": iteration, "tool": "—", "duration_seconds": round(time.perf_counter() - started, 6), "tokens": call_tokens, "observation": observation}
                state["steps"].append(step)
                print(f"Step {iteration} Observation: {observation}")
                break

            if "final" in response:
                answer = str(response["final"])
                if FINAL_ANSWER_MARKER.lower() not in answer.lower():
                    answer = f"{FINAL_ANSWER_MARKER}: {answer}"
                state["status"] = "completed"
                state["final_answer"] = answer
                step = {"step": iteration, "tool": "—", "duration_seconds": round(time.perf_counter() - started, 6), "tokens": call_tokens, "observation": "completed"}
                state["steps"].append(step)
                print(f"Step {iteration} Action: return final answer")
                print(f"Step {iteration} Observation: completed")
                print(answer)
                break

            name = response.get("tool")
            args = response.get("arguments")
            if not isinstance(name, str) or not isinstance(args, dict):
                raise ValueError("LLM response must contain a tool name and arguments object")
            print(f"Step {iteration} Action: {name}({args})")
            observation = execute_tool(name, args)
            elapsed = round(time.perf_counter() - started, 6)
            print(f"Step {iteration} Observation: {observation}")
            state["steps"].append({
                "step": iteration,
                "tool": name,
                "arguments": args,
                "duration_seconds": elapsed,
                "tokens": call_tokens,
                "observation": observation,
            })
            state["messages"].append({"role": "assistant", "content": response})
            state["messages"].append({"role": "tool", "name": name, "content": observation})
        except Exception as exc:
            state["status"] = "error"
            state["error"] = f"{ERROR_STOP}: {exc}"
            elapsed = round(time.perf_counter() - started, 6)
            state["steps"].append({"step": iteration, "tool": "—", "duration_seconds": elapsed, "tokens": 0, "observation": state["error"]})
            print(f"Step {iteration} Observation: {state['error']}")
            break
    else:
        state["status"] = "iteration_limit"
        state["message"] = f"Stopped: reached iteration limit ({max_iterations}) without a Final Answer."
        print(state["message"])

    if state["status"] == "running":
        state["status"] = "iteration_limit"
        state["message"] = f"Stopped: reached iteration limit ({max_iterations}) without a Final Answer."
        print(state["message"])
    return state


class ScriptedLLM:
    """Offline LLM stand-in with deterministic responses and token counts."""

    def __init__(self, responses: list[dict[str, Any]]):
        self.responses = iter(responses)

    def __call__(self, messages: list[dict[str, Any]], schemas: list[dict[str, Any]]) -> dict[str, Any]:
        assert messages and schemas
        try:
            return next(self.responses)
        except StopIteration:
            return {"thought": "Continue looking for information.", "tool": "get_sales", "arguments": {"month": "March"}, "tokens_used": 8}


def print_summary(state: dict[str, Any]) -> None:
    print("\nStep summary")
    print(f"{'Step':<6}{'Tool':<16}{'Duration (s)':<16}{'Tokens':<8}")
    for step in state["steps"]:
        print(f"{step['step']:<6}{step['tool']:<16}{step['duration_seconds']:<16}{step['tokens']:<8}")


def main() -> None:
    print("=== Run 1: completed sales calculation ===")
    successful_state = run_agent(
        "What were total sales in March, and what is 12% of that?",
        ScriptedLLM([
            {"thought": "Look up March sales.", "tool": "get_sales", "arguments": {"month": "March"}, "tokens_used": 12},
            {"thought": "Calculate 12 percent of the total.", "tool": "calculate", "arguments": {"expression": "482000*0.12"}, "tokens_used": 10},
            {"thought": "Both values are available.", "final": "Final Answer: March sales were 482000 and 12% of that is 57840.", "tokens_used": 14},
        ]),
        token_budget=100,
    )
    save_state(successful_state, "agent_state_completed.json")
    reloaded = load_state("agent_state_completed.json")
    print("\nReloaded completed state:")
    print(json.dumps(reloaded, indent=2))
    print_summary(reloaded)

    print("\n=== Run 2: iteration limit ===")
    limited_state = run_agent(
        "Keep checking March sales but do not provide a final answer.",
        ScriptedLLM([]),
        max_iterations=MAX_ITERATIONS,
        token_budget=1000,
    )
    print("\nFinal state for iteration-limited run:")
    print(json.dumps(limited_state, indent=2))


if __name__ == "__main__":
    main()
