# Review feature (Exam maintenance and My flags)

## Purpose

What people who maintain exams use, and what readers use to follow their own flags. Exam maintenance (page `/review`) is the maintainers' hub: verify new questions, deal with problems, answer flags, correct case studies and scenarios, browse and fix any question, manage the areas, and look at retired questions. My flags (page `/flags`) lists the flags a person sent with the answers.

## Where it fits

A feature folder of the frontend. It imports `shared/` and `domain/` (`QuestionCard`, `QuestionWithSource`, `AreaEditor`, `flags`). It imports no other feature. Routes (declared in `app/App.jsx`):

| Route | Component |
|-------|-----------|
| `/review` | `ExamMaintenance` |
| `/flags` | `MyFlags` |

Both are opened from the user menu, which shows the badge counts (`GET /api/auth/badges/`). Admins see every exam in Exam maintenance; a maintainer sees the exams assigned to them; the server enforces this. The editor opens from a question's Edit link with `?review=1`, so saving returns here.

## Files

| File | What it does |
|------|--------------|
| `ExamMaintenance.jsx` | The page: tabs (To verify, Problems, Flags, Cases & scenarios, Questions, Areas, Checks, Retired) kept in the URL (`kind`, `exam`, `problem`, `state`, `page`), the list of the open kind with Verify and edit actions, exam filter. |
| `QuestionBrowser.jsx` | The Questions tab: exam picker, search by number or words, every question of the exam including retired ones, verify and delete. |
| `ChecksTab.jsx` | The Checks tab: source note, counts per verdict, a filter (not checked, needs a look, all), a paged list of questions with a short preview and their check, and for admins a checkbox per question plus select all and "Check selected" (confirm, progress while a run polls). |
| `QuestionCheck.jsx` | The Check action of one question in the Questions tab (admins only) and its verdict (maintainers see it); nothing when the provider has no source. |
| `CheckResult.jsx` | A verdict chip with a collapsible explanation, proposed answer and sources; shows a stale hint. |
| `usePollWhile.js` | Calls a function every interval while a flag is on. |
| `checks.js` | Verdict labels and chip classes, summary rows, finding sorting, limit parsing, safe source links, and the polling stop rules. |
| `ExamPicker.jsx` | A search box that narrows a select of exams. |
| `FlagReview.jsx` | The Flags tab: one card per question and kind, accept or deny with a note, optionally retire the question. |
| `MyFlags.jsx` | A person's own flags with the maintainer's answer, withdraw, and marking answers as seen. |
| `PanelsManager.jsx` | The Cases & scenarios tab: every panel of an exam with its questions, read and edit. |
| `PanelEditDialog.jsx` | Edits a panel's title, kind and text; its id stays, so questions stay linked. |
| `AreasTab.jsx` | The Areas tab: renames, adds and reorders areas (admins may also remove one) using the shared `AreaEditor`. |
| `AreaPicker.jsx` | A select that assigns an area to a question. |
| `ProblemList.jsx` | The open problems of one question (no area, reveal only) with the action for each. |
| `useProblemActions.js` | Set-area and accept or reopen actions for problems, with optimistic removal from the list. |
| `problemNotices.js` | Notice texts for those actions and whether an action takes the question out of the open list. |

## How it works

- `GET /api/review/?kind=&exam=&problem=&state=&page=&page_size=10` returns a page of questions plus counts per kind and per problem kind; the tab labels show the counts. The Flags, Cases & scenarios, Questions and Areas tabs have their own data.
- Verifying, accepting a problem, setting an area, retiring and deleting leave the list at once (`optimistically`) and come back if the call fails. Every write sends the question's `version` as `If-Match`; a 409 means someone changed it first.
- Flags: an accept needs no note, a denial needs one and settles every open flag of that kind on the question; accepting a retired flag can retire the question. The person who flagged sees the answer in My flags and a badge until they open it.
- Retired questions are inactive for users but not deleted; the Retire and Reactivate buttons live here (through `QuestionCard`'s flag actions), and the Retired tab lists them.
- Problems are of two kinds: a question without an area (`no_area`) and a reveal-only question whose answer is not written out (`reveal_only`); a maintainer can accept one as fine.

- Checks are made asynchronously by an agent. After queuing, the exam tab asks `GET /api/exams/<slug>/checks/` every 10 s and shows done of queued; it passes `since` (the moment the run was queued) and stops when every queued question has a newer check (`checked_since`), or the numbers did not change for 6 answers (a minute). A single question polls every 5 s for up to 2 minutes until a newer `checked_at` shows. Leaving the tab stops polling. Source links from the model are shown only when they are http or https.

## Interfaces

Calls `GET /api/review/`, `GET /api/review/flags/`, `POST /api/flags/<exam>/<id>/resolve/`, `GET /api/flags/mine/`, `POST /api/flags/seen/`, `DELETE /api/flags/<exam>/<id>/`, `GET` and `PATCH /api/exams/<slug>/panels/`, `GET` and `PUT /api/exams/<slug>/areas/`, `POST /api/exams/<slug>/questions/area/`, `POST /api/questions/<id>/verify/`, `/accept/`, `/retire/`, `GET /api/exams/<slug>/questions/?q=`, `GET` and `POST /api/questions/<id>/check/`, `GET` and `POST /api/exams/<slug>/checks/`.

## Tests

`problemNotices.test.js` and `checks.test.js` sit next to their files. Run `docker compose exec frontend npm test`. UI checks (`frontend/uicheck/run.sh <name>`, backend with `AUTH_MODE=local`): `review_flows` (maintenance verify, delete and decisions with delayed and failing requests), `maintenance` (Questions tab search), `admin` (Cases & scenarios list and preview dialog scrolling), `mobile`.

## Gotchas

- What maintainers can do belongs here, not in the admin feature; the admin page has only what needs the admin role.
- The question list on a tab is a server page: after a change the page is re-clamped (`useClampedPage`), so deleting the last row of a page does not leave an empty page.
