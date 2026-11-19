# Voice practice

## Purpose

A prototype of practising by voice: the page listens (browser speech recognition), the server picks a question, understands what was said, grades the answer and says what comes next, and the page speaks it. It is admin only.

## Where it fits

Part of layer `assistants`. It imports from `ai` (`llm`, the prompt folder), `accounts` (`IsAppAdmin`), `core` and the sibling `mcp_data` (`service`), so it grades and saves progress exactly like the MCP server. Only `assistants/urls.py` imports it. The page is `frontend/src/features/voice/` (user menu, Voice practice, `/voice`).

## Files

| File | What it does |
|------|--------------|
| `turn.py` | `turn`: starts with a question, or reacts to a command or spoken answer; turns questions and results into text to read aloud; asks the model what the person meant. |
| `views.py` | `VoiceTurn`: admin-only endpoint with input checks and error mapping. |

## How it works

`POST /api/voice/turn/` takes `{exam, token?, utterance?, command?, history?}` and returns `{say, token, finished}`.

- No `token`: the next unanswered question (`service.next_question`) is read out, with its token.
- With a `token` the question is reloaded from it (a bad or expired token is a 400). A `command` of `repeat`, `skip` or `stop` is handled without the model (the page catches one-word commands itself). Otherwise the chat model (`FOUNDRY_ASSISTANT_DEPLOYMENT`, effort low, strict schema `{intent, answer_json, reply}`, prompt `voice_prompt.md`) classifies the utterance as `answer`, `give_up`, `repeat`, `skip`, `stop` or `chat`.
- `answer` is graded and saved (`service.check_answer`), the result is spoken ("Correct.", or "Not quite." with the right answer and up to 500 characters of explanation) and the next question follows. `give_up` reveals the answer and counts as missed. `chat` is free talk about earlier results, hints and topics, answered with `reply`. An utterance with no usable answer gets the model's reply or "I did not catch an answer".
- `history` is the last 12 turns `{role, content}` (each cut to 1,500 characters) kept by the page; the server keeps no session.
- Model calls use `[voice] model_attempts` (2) and `model_timeout_seconds` (15) so a turn stays below the 45 s gateway limit; the page retries a failed utterance once and then says so.

The page uses the browser's speech recognition and synthesis (Chrome on Android) and the Screen Wake Lock; the screen must stay on and unlocked, because browsers pause recognition when it locks.

The flow of one turn:

```mermaid
flowchart TB
    start(["POST voice/turn"]) --> tok{"token?"}
    tok -->|no| nxt["next_question, read it out"]
    tok -->|yes| cmd{"command?"}
    cmd -->|yes| fixed["repeat, skip or stop without the model"]
    cmd -->|no| llm["model classifies the utterance"]
    llm --> act["grade, give up, repeat, skip, stop or chat"]
```

## Interfaces

- `POST /api/voice/turn/`, admin only. Utterance at most 1,000 characters. A model failure is a 502 "The voice model did not answer"; an assistant error (unknown exam, expired question) is a 400.
- Only choice, dropdown, drag and drop, ordering and statements questions are asked (reveal-only questions cannot be graded); pictures cannot be spoken, so the question text says so.
- A model failure answers with a fixed message and logs the cause.
- Settings `[voice]` in `system.toml`; environment `FOUNDRY_ASSISTANT_DEPLOYMENT`, `FOUNDRY_ENDPOINT`.

## Tests

`backend/exams/tests/assistants/test_voice.py`. Run `docker compose exec backend python manage.py test exams.tests.assistants --parallel 4`.
