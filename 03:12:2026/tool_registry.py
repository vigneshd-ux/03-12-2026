"""A small, mock tool registry with validation and JSON-schema descriptions."""

import ast
import operator
from typing import Any, Callable

MAX_ITERATIONS = 15
FINAL_ANSWER_MARKER = "Final Answer"
ERROR_STOP = "Error: tool execution stopped"


# Mock database, knowledge base, and email outbox.
SALES_DB = {
    "March": {"total": 482000, "currency": "USD", "transactions": 0},
    "2026-11": {"total": 128450.75, "currency": "USD", "transactions": 342},
    "2026-10": {"total": 117920.00, "currency": "USD", "transactions": 318},
}
KNOWLEDGE_BASE = [
    {"title": "Refund policy", "text": "Refunds are available within 30 days of purchase."},
    {"title": "Sales reporting", "text": "Monthly sales totals exclude voided transactions."},
]
EMAIL_OUTBOX: list[dict[str, str]] = []


def get_sales(month: str) -> dict[str, Any]:
    """Return mock sales data for a YYYY-MM month."""
    if month not in SALES_DB:
        return {"month": month, "total": 0.0, "currency": "USD", "transactions": 0}
    return {"month": month, **SALES_DB[month]}


def search_kb(query: str) -> list[dict[str, str]]:
    """Search mock knowledge base entries by words in their title or text."""
    terms = query.lower().split()
    matches = [
        entry.copy()
        for entry in KNOWLEDGE_BASE
        if all(term in (entry["title"] + " " + entry["text"]).lower() for term in terms)
    ]
    return matches


# Only arithmetic operators and numeric constants are allowed. No names, calls,
# attributes, indexing, or other Python syntax can be evaluated.
_BINARY_OPERATORS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _calculate_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _calculate_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _calculate_node(node.left)
        right = _calculate_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent magnitude must be at most 100")
        return _BINARY_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        return _UNARY_OPERATORS[type(node.op)](_calculate_node(node.operand))
    raise ValueError("expression contains unsupported syntax")


def calculate(expression: str) -> float:
    """Evaluate basic arithmetic with a restricted AST parser; never uses eval."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _calculate_node(tree)
    except (SyntaxError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError(f"invalid arithmetic expression: {exc}") from exc
    if not isinstance(result, (int, float)):
        raise ValueError("expression did not produce a number")
    return result


def draft_email(to: str, subject: str, body: str) -> dict[str, str]:
    """Save a mock email draft to the in-memory outbox; does not send it."""
    draft = {"to": to, "subject": subject, "body": body, "status": "draft"}
    EMAIL_OUTBOX.append(draft)
    return draft.copy()


TOOL_REGISTRY: dict[str, Callable[..., Any]] = {
    "get_sales": get_sales,
    "search_kb": search_kb,
    "calculate": calculate,
    "draft_email": draft_email,
}

REQUIRED_ARGUMENTS = {
    "get_sales": {"month"},
    "search_kb": {"query"},
    "calculate": {"expression"},
    "draft_email": {"to", "subject", "body"},
}


def execute_tool(name: str, args: dict[str, Any]) -> Any:
    """Execute a registered tool after checking its name and required arguments."""
    if name not in TOOL_REGISTRY:
        raise ValueError(f"unknown tool: {name}")
    if not isinstance(args, dict):
        raise TypeError("tool arguments must be a dictionary")
    missing = REQUIRED_ARGUMENTS[name] - args.keys()
    if missing:
        raise ValueError(f"missing required argument(s) for {name}: {', '.join(sorted(missing))}")
    return TOOL_REGISTRY[name](**args)


def tool_descriptions() -> list[dict[str, Any]]:
    """Return JSON Schema function descriptions suitable for an LLM tool API."""
    return [
        {
            "type": "function",
            "function": {
                "name": "get_sales",
                "description": "Get the sales total and transaction count for a month (YYYY-MM).",
                "parameters": {
                    "type": "object",
                    "properties": {"month": {"type": "string", "description": "Month in YYYY-MM format."}},
                    "required": ["month"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_kb",
                "description": "Search the mock knowledge base for matching entries.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "description": "Search query."}},
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate",
                "description": "Safely calculate a basic arithmetic expression.",
                "parameters": {
                    "type": "object",
                    "properties": {"expression": {"type": "string", "description": "Arithmetic expression; no Python code."}},
                    "required": ["expression"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "draft_email",
                "description": "Create a mock email draft in the outbox; does not send it.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to": {"type": "string", "description": "Recipient email address."},
                        "subject": {"type": "string", "description": "Email subject."},
                        "body": {"type": "string", "description": "Email body."},
                    },
                    "required": ["to", "subject", "body"],
                    "additionalProperties": False,
                },
            },
        },
    ]


def _direct_smoke_checks() -> None:
    """Exercise every tool directly, plus error and safe-parser behavior."""
    print("get_sales:", execute_tool("get_sales", {"month": "2026-11"}))
    print("search_kb:", execute_tool("search_kb", {"query": "monthly sales"}))
    print("calculate:", execute_tool("calculate", {"expression": "(12 + 8) * 2.5"}))
    print("draft_email:", execute_tool("draft_email", {
        "to": "manager@example.com",
        "subject": "November sales",
        "body": "November total: $128,450.75.",
    }))
    print("schema count:", len(tool_descriptions()))
    for name, args in (("delete_everything", {}), ("get_sales", {})):
        try:
            execute_tool(name, args)
        except (TypeError, ValueError) as exc:
            print(f"execute_tool({name!r}, {args!r}) -> Error: {exc}")
    try:
        calculate("__import__('os').system('echo unsafe')")
    except ValueError as exc:
        print("unsafe expression -> Error:", exc)


if __name__ == "__main__":
    _direct_smoke_checks()
