# check

## Purpose

The question check (verifier) pieces that more than one screen uses: the Check action of one question with its verdict, the verdict display, polling while a check runs, and the helpers behind them.

## Where it fits

Part of `domain/`: it imports `shared/` only. Used by the editor (the check of the question being edited), the review tabs (Questions and Checks). Styles: `styles/features/review.css`.

## Files

| File | What it does |
|------|--------------|
| `QuestionCheck.jsx` | The Check action of one question (admins only) and its verdict (maintainers see it); nothing when the provider has no documentation source. |
| `CheckResult.jsx` | A verdict chip with a collapsible explanation, proposed answer and sources; shows a stale hint. |
| `usePollWhile.js` | Calls a function every interval while a flag is on. |
| `checks.js` | Verdict labels and chip classes, summary rows, previews of question text (`excerpt`), safe source links and the polling stop rules (`startRun`, `nextRun`). |

## Gotchas

- A run is counted by `checked_since` (checks newer than the moment it was queued), so re-checking a question that already had a check still finishes.
