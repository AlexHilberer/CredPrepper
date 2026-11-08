# Practice

## Purpose

The server side of practising an exam: composing a timed exam from the verified questions, storing a person's progress (which questions they answered, how well, and the answer they picked) and the history of their exam attempts. The practice screens and the exam mode of the frontend are built on these endpoints. Grading itself happens in the browser, because the answers are part of the question the API returns.

## Where it fits

Layer `practice`, above `questions` and `catalog`. It imports from `core`, `store`, `accounts`, `catalog` and `questions`, and nothing from the layers beside or above it. It is imported by `urls.py` and by `assistants/mcp_data/service.py`, which reuses `service.is_tracking` to decide whether progress may be written.

## Files

| File | What it does |
|------|--------------|
| `urls.py` | Routes of progress, answers, exam start and attempts. |
| `views.py` | The five endpoint groups: progress (GET, PUT, DELETE), stored answers, exam start, attempts (list, create, delete one or all). |
| `exam_mode.py` | `build_exam` (picks the questions of an exam), the area allocation, `is_passed`, and the constants `PASS_PERCENT` and `DEFAULT_COUNT`. |
| `service.py` | `is_tracking(user)`: whether the user's `track_progress` preference is on. |

## How it works

**Building an exam** (`exam_mode.build_exam(rows, count, weights)`), from the light question rows of the exam (retired questions are already hidden by `questions.scan`):

1. Only verified questions are candidates; `count` is capped at their number.
2. One random case study goes first, with up to 5 of its questions (fewer if `count` is smaller), in number order.
3. One random scenario goes last with all its questions, but only a scenario that still fits into the remaining count.
4. The middle is random questions that belong to no panel, spread over the areas: equally, or by the user's `weights` (largest-remainder allocation, never above an area's supply; an area that runs out hands its share on). If the middle is still short, other questions fill it.
5. The middle is shuffled. The response carries the questions, the group sizes `{case_study, scenario}` and `pass_percent`.

**Scoring and time** are decided by the client: every solution is one point (a dropdown blank, a drag and drop target, a statement, a correct choice; a reveal question is worth 1 by self-grading); a choice earns a point per correct tick and loses one per wrong tick, never below 0; blank questions count 0. The default time is 1.5 minutes per question. The server only judges "passed" for an attempt: `points * 100 >= 70 * max_points` (`pass_percent`).

**Progress** is stored per user and exam: for every question the pair `(correct, possible)`, the number of the last question answered, and optionally the picked answer (`response`, a JSON object or list of at most `[progress] max_response_chars` = 2000 characters; all answers of an exam together at most 200,000, beyond which only the result is kept). `PUT` writes nothing when the user's `track_progress` preference is off. `GET .../progress/` returns `{enabled, total, answered, correct, last_number, resume_page}`, where `resume_page` is the page holding the first question after the last one answered, for a given `size`. `GET .../progress/answers/` returns the stored answers (empty when tracking is off) so the runner shows checked answers again.

**Attempts** are finished exams: `{points, max_points, questions, time_limit, time_used, finished_by}` with `finished_by` either `submitted` or `time_up`. They are stored only when tracking is on; listing is newest first.

## Interfaces

All under `/api/`, signed in:

- `GET/PUT/DELETE exams/<slug>/progress/` (PUT body `{number, total, correct, response?}`; a `response` of `null` forgets the stored answer)
- `GET exams/<slug>/progress/answers/`
- `POST exams/<slug>/exam/` `{count?, weights?}` (`weights` is `{area id or "none": number 0..1000}`, at least one above 0; `count` from 1 to the verified total, default `min(60, available)`)
- `GET/POST/DELETE exams/<slug>/attempts/`, `DELETE exams/<slug>/attempts/<id>/`

Settings in `config/system.toml`: `[exam_mode] pass_percent, default_count, max_weight` and `[progress] max_response_chars, max_responses_chars` (each can be overridden with `CERTPREPPER_<SECTION>_<KEY>`). Tables: `progress` and `attempts` (in `store`).

## Tests

`backend/exams/tests/practice/`. Run `docker compose exec backend python manage.py test exams.tests.practice --parallel 4`.

## Gotchas

- Progress counts only the questions that are currently visible (not retired, not deleted), so the numbers move when a question is retired.
- A write that is refused silently (tracking off) still answers 204; the client reads `enabled` from the GET to know.
- Purging a question or deleting a user cleans their progress and attempts; see `questions` and `accounts`.
