# agents/verify_agent

The question verifier as a Foundry hosted agent: a model with the Microsoft Learn tool, run inside an Agent Framework workflow behind the Responses protocol.

## Purpose

Checks exam questions against current Microsoft Learn documentation and stores a verdict with cited sources. When the verdict is outdated, answer_differs or ambiguous and its sources support a correction (`corrected_stem`, `corrected_explanation`, `corrected_answers`), the backend applies it: the question becomes unverified and keeps its previous version for an admin to accept or restore.

## Where it fits

`manage.py verify_questions <exam> --limit N` queues one `verify-requests` message `{exam, numbers}`; the Function's `dispatch_verify` trigger posts it to this agent (`VERIFY_AGENT_URL`). The workflow's single executor builds an `Agent` (the `pdf` Terra deployment through `OpenAIChatClient` (the Responses API: Azure refuses tools on this reasoning model through Chat Completions) with the agent's identity, the Learn MCP server `https://learn.microsoft.com/api/mcp` with `microsoft_docs_search` and `microsoft_docs_fetch` only) and checks the numbers three at a time (a question edited twice while the model worked counts as `changed` and is skipped). Each answer is a structured `Verdict` that `exams.questions.verification.save_result` normalises and stores in `qchecks`; `manage.py verify_report <exam>` summarises them. The agent's instructions (verdict meanings, citation rules, prefer `inconclusive` when unsure) are in `prompt.md` next to `main.py`. The image is built from `deploy/agent.Dockerfile` with `AGENT=verify_agent`.

## Files

| File | Purpose |
|---|---|
| `main.py` | `VerifyRequest`, the `Verdict` schema and `run_verify` (the agent with the Learn tool), which `common.host.serve` hosts behind the Responses protocol (see [`agents/common`](../common/README.md)) |
| `requirements.txt` | Pinned prerelease hosting packages and the OpenAI client of the Agent Framework |

## Gotchas

- Structured output together with tool calls on the Terra model is the least certain part; a question whose answer cannot be parsed is stored as `inconclusive` with the reason.
- The Learn MCP server is public and rate-limited without published numbers; a failing tool call ends in `inconclusive`, not in a failed run. `?maxTokenBudget=` is not documented and not used.
- The workflow name (`verify-v1`) and executor id must stay stable, or in-flight checkpoints are orphaned.
- The question's exhibit pictures (at most four, each under 4 MB) go to the model with the text; a question whose picture is missing or too big is still judged on its text and is often `inconclusive`.
