# Catalog feature

## Purpose

The browsing part of the app: the home page with the provider cards and the exam search, a provider's exam list grouped by level, and the landing page of one exam (progress, exam history, about text, question counts, areas, links into practice, exam mode, the editor and the PDF export). Every signed-in person uses it; admins also get the buttons that create and delete providers and exams.

## Where it fits

A feature folder of the frontend. It imports only `shared/` (api, auth session, `useFetch`, `useIsStale`, `useAction`, `Status`, `Notice`, `Breadcrumbs`, `ConfirmDialog`, `MarkdownField`, `RichText`, `Icon`, search and format helpers) and `domain/` (`NewProviderDialog`, `NewExamDialog`, `ConfirmDeleteDialog`, `ExportDialog`, `examSession`, `examMode`, `questionTypes`). It imports no other feature. Routes (declared in `app/App.jsx`):

| Route | Component |
|-------|-----------|
| `/` | `Home` |
| `/:providerSlug` | `ExamList` |
| `/:providerSlug/:examSlug` | `ExamLanding` |

The landing page links to the other features: `/<provider>/<exam>/questions` (practice), `/exam` (exam mode), `/new` (the editor).

## Files

| File | What it does |
|------|--------------|
| `Home.jsx` | Home page: search box, totals (exams, questions, providers), provider cards, admin "New provider" button. |
| `ExamSearch.jsx` | The search box with a result dropdown (at most 8, uses `searchExams`); Enter opens the first hit. |
| `ExamList.jsx` | One provider's exams: filter field, level accordions, admin buttons for a new exam and for deleting the provider. |
| `LevelAccordions.jsx` | Renders the level groups as accordions and remembers open or closed groups in `localStorage` under `levels:<provider>`. |
| `levels.js` | Pure logic: `groupByLevel` (provider's levels in order, then Other, then Retired), which groups start open, remembered choices. |
| `ExamCard.jsx` | A card for one exam: code, title, question count, retired or active chip. |
| `RetiredChip.jsx` | The Active or Retired chip. |
| `ProviderLogo.jsx` | The provider logo: `logo_url` from the API, else a bundled `assets/providers/<slug>.svg`, else the initial letter. |
| `ExamLanding.jsx` | Landing page of an exam: hero, action buttons (start or continue practicing, start or resume exam, add a question, export, admin delete), progress, history, about, counts, areas. |
| `ExamAbout.jsx` | The About panel (level chip, Markdown description, official page URL); maintainers edit it in place through `api.updateExam`. |
| `PinnedExams.jsx` | The pinned section of the start page: a card per pinned exam, in pin order, each with an unpin button; nothing when none is pinned. |
| `catalogHelp.js` | The text behind the "?" on Pinned exams. |
| `QuickActions.jsx` | The shortcuts under the search of the start page: Import questions (PDF), Exam maintenance (only for people who maintain an exam) and My flags, with their badges. |
| `ProgressPanel.jsx` | "Your progress" bar with Continue and a confirmed Reset progress; hidden when progress tracking is off or nothing was answered. |
| `progress.js` | `describeProgress` (percent answered and correct), `continueUrl` (runner link with `page` and `focus` of the first unanswered question). |
| `AttemptHistory.jsx` | Table of the person's exam-mode attempts with delete one and delete all. |

## How it works

- The provider and exam lists come from `api.providers`, `api.allExams`, `api.exams(provider)` and `api.exam(slug)`. These GETs go through the request cache in `shared/lib/requestCache.js` (5 minutes); a write clears it.
- Levels are the provider's own ordered list; an exam whose level is not in the list falls under Other, retired exams under Retired (closed by default). While searching every group is open.
- The landing page asks `api.progress` once; when the person has answered something the main button becomes "Continue practicing" and opens the runner at `resume_page`. "Resume exam" appears when `loadSession(user.id, slug)` finds an unfinished exam session in `localStorage`.
- Deleting an exam needs the exam code typed in `ConfirmDeleteDialog`; the delete is soft on the server and the person returns to the provider page with a notice in the router state.
- `ExamAbout` shows an Edit button only when `exam.can_maintain` is true.

## Interfaces

Uses `GET /api/providers/`, `GET /api/exams/`, `GET /api/providers/<slug>/exams/`, `GET /api/exams/<slug>/`, `GET/DELETE /api/exams/<slug>/progress/`, `GET/DELETE /api/exams/<slug>/attempts/`, `PATCH /api/exams/<slug>/` for the About text, `DELETE /api/exams/<slug>/` and `DELETE /api/providers/<slug>/` (the provider's delete button lives in `ExamList`). Browser storage key: `levels:<provider>`.

## Tests

Vitest tests sit next to the file they test: `levels.test.js` and `progress.test.js`. Run `docker compose exec frontend npm test`. Browser checks in `frontend/uicheck` that visit these screens: `mobile` (home, provider list and landing at phone width), `visual` (screenshots at desktop and phone width). Run them with `frontend/uicheck/run.sh <name>` (backend with `AUTH_MODE=local`).

## Gotchas

- Provider logos are picked up by `import.meta.glob` at build time, so a new `assets/providers/<slug>.svg` needs a Vite restart or rebuild.
- The remembered accordion choices are only a convenience; they go through `safeStorage`, so blocked storage means they are simply not remembered.
- `ExamList` hides the exams of the previous provider while another provider's list loads (`useIsStale`), so a spinner shows instead.
