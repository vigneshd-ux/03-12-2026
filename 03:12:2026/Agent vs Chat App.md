# Task 1: Agent vs. Chat App

## Comparison

| Chat app: one LLM call per message | Agent: repeated observe–decide–act loop |
|---|---|
| Takes a prompt and produces a response in one model call. | Breaks a goal into steps, selects tools, checks results, and repeats—often 5–20 model/tool calls for a multi-step task. |
| Best for answering questions, explaining concepts, drafting, or summarizing information already provided. | Best when a goal requires multiple dependent actions, external systems, or checking whether an action succeeded. |
| Usually does not take actions in other systems; the user performs any follow-up. | Can use tools such as search, databases, calendars, and email, subject to permissions and limits. |
| Straightforward and predictable; low setup and fewer opportunities for tool errors. | More capable across workflows, but slower and more expensive; tool errors or a mistaken decision can compound. |

## Tasks suited to an agent

1. **Process a customer refund:** find the order, check its status and refund policy, issue an eligible refund, and notify the customer.
2. **Prepare a sales report:** retrieve sales from several sources, reconcile totals, create a summary, and send it to the right people.
3. **Schedule a meeting:** compare attendees’ availability, find a shared slot, create the calendar event, and send invitations.

## Tasks better suited to chat or a script

1. **Explain a concept or answer a question from supplied text:** a normal chat response is enough.
2. **Convert a fixed CSV format or calculate a known formula over many rows:** a script is faster, repeatable, and easier to validate.
3. **Send the same approved weekly report using a fixed template and fixed data source:** a scheduled script is simpler and more predictable than an agent.

## Hand-written ReAct trace

**Task:** Find our total sales last month and email the summary to the manager.

*Assumption for this example: “last month” means the previous calendar month; the organization has an authorized sales system and a known manager address. An actual workflow should confirm the reporting period and recipient if either is ambiguous.*

1. **Thought:** I need the previous calendar month’s sales, a reliable total, and a concise summary for the manager. First I should get the reporting period and retrieve the sales records.
   **Action:** Query the sales system for finalized sales dated within the previous calendar month, including currency and any excluded or refunded transactions.
   **Observation:** The system returns the matching records and reports the date range, record count, and currencies.

2. **Thought:** I should check that the results cover the full period and use a consistent currency before adding them.
   **Action:** Validate the date range and record count; aggregate net sales by currency, applying the organization’s definition of sales and its refund rules.
   **Observation:** The records cover the requested month. The result is a total of [amount] [currency], based on [count] transactions, with [refund treatment].

3. **Thought:** I have a total and the basis for it. I should verify the manager’s email address before sending, then prepare a short, factual summary.
   **Action:** Look up the manager in the company directory and draft an email showing the reporting period, total, transaction count, and refund treatment.
   **Observation:** The directory returns [manager name] at [email address]; the draft is ready for review/send.

4. **Thought:** The recipient and figures are confirmed. Send the summary and check that delivery was accepted.
   **Action:** Send the email to the verified manager address, then inspect the email system’s send result.
   **Observation:** The email system confirms the message was sent to [email address].

## Tools this task needs

- **Sales-system query/report tool:** retrieve finalized sales for a date range, with currency and refund/void details.
- **Aggregation or calculation tool:** total the records consistently and validate counts. This could be built into the sales report tool.
- **Company directory tool:** verify the manager’s name and email address.
- **Email tool:** draft and send the summary, then return a delivery/send status.

## Four-line risk of an agent without limits

An agent can keep calling tools, consuming time and money without reaching the goal.
A mistaken interpretation can lead it to act on the wrong records or contact the wrong person.
Repeated actions can create duplicate emails, transactions, or other hard-to-reverse changes.
Use call, time, and spending limits, restrict permissions, and require approval for consequential actions.
