# Voice practice feature (prototype)

## Purpose

An admin-only prototype of practising by voice: the page reads a question aloud, listens for the spoken answer, says whether it was right and goes on. The person can also talk freely (ask why an answer was wrong, ask for a hint) and say repeat, skip, I give up or stop. It is meant for a phone in Chrome on Android; it has not been tried on a phone yet.

## Where it fits

A feature folder of the frontend. It imports only `shared/` (`api`, `PageTitle`, `Status`, `useFetch`). It imports no other feature. It is routed at `/voice` (`VoicePractice`, in `app/App.jsx`), shown only to admins ("Only admins can open voice practice." for everyone else), and linked from the user menu as Voice practice. The server side is `POST /api/voice/turn/`, which uses the same grading and progress as the MCP server.

## Files

| File | What it does |
|------|--------------|
| `VoicePractice.jsx` | The page: exam picker, start and stop, browser speech recognition and synthesis, Screen Wake Lock, the chat log, one retry of a failed utterance. |
| `voice.js` | Pure helpers: `voiceSupport` (what the browser can do) and `spokenCommand` (a one-word command such as repeat, skip, stop that needs no model). |

## How it works

- `start` begins a session with no token; the server answers `{say, token, finished}` with the first question. The token identifies the question being asked; the page sends it back with every answer. The server keeps no session, so the page sends the last 12 turns (`history`) with each request.
- Spoken one-word commands (`spokenCommand`) go as `command` and need no model; anything else goes as `utterance`, and the server's model decides whether it is an answer, giving up, a repeat, a skip, stopping or free chat.
- The page uses the browser's speech recognition (`SpeechRecognition` or `webkitSpeechRecognition`, language `en-US`) and speech synthesis; without them it shows "Use Chrome on Android".
- The Screen Wake Lock keeps the screen on, and the page needs the screen unlocked: browsers pause recognition when the screen locks. When the tab becomes visible again the page re-requests the lock and listening.
- A failed turn with an utterance is retried once after a second, then the page says it lost the connection and asks again. The server limits each turn to stay under the 45 second gateway limit.

## Interfaces

Calls `GET /api/exams/` (the picker) and `POST /api/voice/turn/` `{exam, token?, utterance?, command?, history?}`. No browser storage.

## Related

The MCP server (assistants such as Claude or ChatGPT connected through Settings) uses the same question service and grading on the backend, so progress made by voice or through a connector appears in the web app.

## Tests

`voice.test.js` next to the file covers `voiceSupport` and `spokenCommand`. Run `docker compose exec frontend npm test`. No UI check script covers this page, because speech APIs are not available in the Playwright image.

## Gotchas

- Speech recognition pauses when the phone locks; keep the page open and the phone unlocked.
- The prototype is admin only on purpose; the route shows a message instead of the page for other roles.
