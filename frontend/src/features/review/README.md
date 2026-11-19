# Review feature (Exam maintenance and My flags)

Exam maintenance for the people who look after exams, and My flags for readers who sent flags.

## Purpose

What people who maintain exams use, and what readers use to follow their own flags. Exam maintenance (page `/review`) is the maintainers' hub: one Questions list (what needs review, problems, retired, check results, everything) with search and filters, answering flags, correcting case studies and scenarios, and managing the areas. My flags (page `/flags`) lists the flags a person sent with the answers.

## Where it fits

A feature folder of the frontend. It imports `shared/` and `domain/` (`QuestionCard`, `QuestionWithSource`, `CheckResult`, `ExamPicker`, `AreaEditor`, `flags`); the practice filter menu is not reused because features may not import each other. It imports no other feature. Routes (declared in `app/App.jsx`):

| Route | Component |
|-------|-----------|
| `/review` | `ExamMaintenance` |
| `/flags` | `MyFlags` |

Both are opened from the user menu, which shows the badge counts (`GET /api/auth/badges/`). Admins see every exam in Exam maintenance; a maintainer sees the exams assigned to them; the server enforces this. The editor opens from a question's Edit link with `?review=1`, so saving returns here.

## Files

| File | What it does |
|------|--------------|
| `ExamMaintenance.jsx` | The page: tabs Questions, Flags, Cases & scenarios, Areas kept in the URL (`kind`, `exam`). The Flags tab shows the open count. |
| `QuestionsTab.jsx` | The Questions tab: exam picker (empty is All exams), search, preset chips (with live counts, a one-line description under the chosen one; Verifier opens a second row with its states), problem selectors, filters, verdict summary of the chosen exam, admin selection and "Check selected", the list and its footer. |
| `reviewHelp.js` | The texts behind the "?" tips of Exam maintenance (one per tab beside its intro line, plus presets, verifier, filters, selection cap, search, row actions). |
| `useVerifierCounts.js` | The sizes behind the verifier switch (needs a look, not checked, still correct, all) for the current exam, search, area and type, read only while the Verifier preset is open. |
| `BrowseFilters.jsx` | The Filters disclosure with its "?" (areas of the chosen exam, question types, check results as checkbox groups); open at first on wide screens only. |
| `ReviewQuestionItem.jsx` | One row: the question text and chips (exam, number, type, area, status, verdict, "Changed by the verifier" with its tip; the open problems only while closed, so a label shows once) and Verify while closed; opened, the problem actions, check, earlier-version note, source pages and the whole `QuestionCard` with Edit, Retire or Reactivate and Delete as the question's flags allow. |
| `browse.js` | Presets and verifier states, filter constants, how the URL becomes the request (`browseRequest`, which maps the verifier states onto the backend presets), `rowQuestion`, the 3-character cross-exam search rule and `migrateKind` (a `kind` value that names a preset opens the Questions tab with it). |
| `useCheckRun.js` | The admin's selection of questions to check and the run it starts, with progress polling. |
| `FlagReview.jsx` | The Flags tab: one card per question and kind, accept or deny with a note, optionally retire the question. |
| `MyFlags.jsx` | A person's own flags with the maintainer's answer, withdraw, and marking answers as seen. |
| `PanelsManager.jsx` | The Cases & scenarios tab: every panel of an exam with its questions, read and edit. |
| `PanelEditDialog.jsx` | Edits a panel's title, kind and text; its id stays, so questions stay linked. |
| `AreasTab.jsx` | Re-export of `domain/exam/AreasPanel.jsx`, the Areas tab (the Admin page uses the same panel). |
| `AreaPicker.jsx` | A select that assigns an area to a question. |
| `ProblemList.jsx` | The problems of one question (no area, reveal only) with the action for each. |
| `useProblemActions.js` | Set-area and accept or reopen actions for problems, with optimistic removal from the list. |
| `problemNotices.js` | Notice texts for those actions and whether an action takes the question out of the open list. |

## How it works

```mermaid
flowchart TB
  filters["URL: exam, q, preset, check, area, type, verdict, problem, state, page"] --> req[browseRequest]
  req --> browse["GET /api/questions/browse/"]
  browse --> rows[ReviewQuestionItem rows]
  browse -->|"counts"| chips[Preset chips]
  rows -->|"Verify"| verify["POST verify (optimistic)"]
  rows -->|"opened: earlier version"| compare["QuestionCompareDialog, Restore"]
  rows -->|"admin selection"| run[useCheckRun]
  run -->|"POST checks/selected"| poll["poll GET checks/selected every 10 s"]
  poll -->|"done or stalled"| browse
```

- The Questions tab reads `GET /api/questions/browse/` (`usePagedList` keeps `exam`, `q`, `preset`, `area`, `type`, `verdict`, `problem`, `state`, `page` in the URL). Without an exam it covers every exam the person maintains; `preset` is one of unverified (default, "Needs review"), problems ("No area or reveal-only"), retired, verifier, all. The chips show `counts` of the current scope; Verifier appears only when something in the scope is checkable. With Verifier a second row switches the state (`check` param): Needs a look (default, backend `findings`), Not checked (`unchecked`), Still correct (`all` with `verdict=ok`) and All (`all`, which also lists questions of exams that cannot be checked, as the server cannot narrow it). Their counts come from two extra requests. A search across all exams needs 3 characters and runs on Enter or Search, because it reads every exam's documents and can take many seconds; the list dims while it loads. Areas can be filtered only inside one exam.
- Opening a row shows the whole `QuestionCard`; for a question the verifier changed, the earlier-version note opens the side-by-side compare dialog and a maintainer can restore the earlier version (`domain/question/PreviousVersion`).
- Roles: a maintainer sees only their exams and the results of checks; only admins get checkboxes, "Select all (N)" (the server sends the ids of up to 300 matches, "the first 300 of M" beyond that), "Check selected (n)" and the per-question Check button. Verify, Edit, Retire and Delete follow the question's `can_verify`, `can_edit` and `can_delete`.
- Verifying, accepting a problem, setting an area, retiring and deleting leave the list at once (`optimistically`) and come back if the call fails. Every write sends the question's `version` as `If-Match`; a 409 means someone changed it first.
- Flags: an accept needs no note, a denial needs one and settles every open flag of that kind on the question; accepting a retired flag can retire the question. The person who flagged sees the answer in My flags and a badge until they open it.
- The Questions tab is where maintainers work; the admin page has only what needs the admin role.
- A new filter, search, preset or page hides the old rows behind the spinner (`usePagedList().isSwitching`); a reload after verify, retire, delete or restore keeps them. The page is re-clamped after a change (`useClampedPage`), so deleting the last row of a page leaves no empty page.
- Still correct and All both use `preset=all`; the Check result filter is hidden for Still correct because that state is itself a verdict filter.
- Retired questions are inactive for users but not deleted; the Retire and Reactivate buttons live in an opened row (through `QuestionCard`'s flag actions).
- Problems are of two kinds: a question without an area (`no_area`) and a reveal-only question whose answer is not written out (`reveal_only`); a maintainer can accept one as fine.
- Checks are made asynchronously by an agent. After queuing, the tab asks `GET /api/checks/selected/?since=...` every 10 s and shows done of queued; it stops when every queued question has a newer check, or the count did not change for 6 answers (a minute), then reloads the list. A single question polls every 5 s for up to 2 minutes until a newer `checked_at` shows. Leaving the tab stops polling. Source links from the model are shown only when they are http or https.

## Interfaces

Calls `GET /api/questions/browse/`, `GET /api/auth/badges/` (the Flags count), `GET /api/review/flags/`, `POST /api/flags/<exam>/<id>/resolve/`, `GET /api/flags/mine/`, `POST /api/flags/seen/`, `DELETE /api/flags/<exam>/<id>/`, `GET` and `PATCH /api/exams/<slug>/panels/`, `GET` and `PUT /api/exams/<slug>/areas/`, `POST /api/exams/<slug>/questions/area/`, `POST /api/questions/<id>/verify/`, `/accept/`, `/retire/`, `GET` and `POST /api/questions/<id>/check/`, `GET` and `POST /api/exams/<slug>/checks/`, `GET` and `POST /api/checks/selected/`.

## Tests

`problemNotices.test.js` and `browse.test.js` sit next to their files. Run `docker compose exec frontend npm test`. UI checks (`frontend/uicheck/run.sh <name>`, backend with `AUTH_MODE=local`): `review_flows` (verify with delayed and failing requests, delete, import decisions), `maintenance` (Questions tab search and Areas), `checks_tab` (Questions tab at phone widths: selection, opening a row), `review_layout` (source pages beside a question), `previous_version`, `touch`, `admin` (Cases & scenarios), `mobile`.
