# src

## Purpose

All source code of the React app. Code is split into four layers so that dependencies point one way and a screen can be changed without touching unrelated ones. `main.jsx` is the entry point.

## Where it fits

Built by Vite from `../index.html`, which loads `main.jsx`. Everything uses relative imports (no alias). The import rule, enforced by `architecture.test.js`:

```mermaid
flowchart TD
  main["main.jsx"] --> app
  app["app/ (shell, routes, menu)"] --> features
  features["features/&lt;name&gt;/ (one per area)"] --> domain
  features --> shared
  domain["domain/ (question and exam building blocks)"] --> shared
  shared["shared/ (ui, lib, hooks, session)"]
  features -. "editor and imports only" .-> qf["features/question-form"]
```

- `shared/` imports nothing outside itself.
- `domain/` may import `shared/` and itself.
- `features/<name>/` may import `shared/` and `domain/`, and its own files. No feature imports another feature, with one exception: `editor` and `imports` may import `features/question-form`.
- `app/` and `main.jsx` may import everything. Only `main.jsx` and `app/` use `app/`.
- Every source file lives in one of the four folders (plus `styles/` and `assets/`, which hold no logic); only `main.jsx` and `architecture.test.js` sit at the top.

## Files

| File | What it does |
|------|--------------|
| `main.jsx` | Entry point: renders `App` inside `BrowserRouter`, `AuthProvider` and `NotifyProvider` (in that order, under `React.StrictMode`) and imports the styles. |
| `features/` | One folder per screen area: `account`, `admin`, `catalog`, `editor`, `exam-mode`, `imports`, `practice`, `question-form`, `review`, `voice`. |

The other folders are documented in their own READMEs: [app/](app/README.md), [shared/](shared/README.md), [domain/](domain/README.md), [styles/](styles/README.md) and [assets/](assets/README.md). Some features have a README of their own, for example [features/catalog/](features/catalog/README.md), [features/practice/](features/practice/README.md) and [features/exam-mode/](features/exam-mode/README.md).

## How it works

`main.jsx` wraps the app in the router, the session provider (`shared/session/auth.jsx`: who is signed in, badge counts) and the banner provider (`shared/session/notify.jsx`). `app/App.jsx` shows a spinner while the session is unknown, the login page when nobody is signed in, and the routes below once someone is. Every route change is reported as a page view, and an error boundary shows a message instead of a blank page and resets when the path changes.

Routes (all defined in `app/App.jsx`, all behind sign-in):

| Path | Screen | Notes |
|------|--------|-------|
| `/` | `features/catalog/Home` | Provider list and exam search. |
| `/:providerSlug` | `features/catalog/ExamList` | Exams of one provider, grouped by level. |
| `/:providerSlug/:examSlug` | `features/catalog/ExamLanding` | Exam page: progress, PDFs, links to practice and exam mode. |
| `/:providerSlug/:examSlug/questions` | `features/practice/ExamRunner` | Practice, filters and options kept in the URL. |
| `/:providerSlug/:examSlug/exam` | `features/exam-mode/ExamMode` | Timed exam: setup, running, self-check, result. |
| `/:providerSlug/:examSlug/new` | `features/editor/QuestionEditor` | Add a question. |
| `/:providerSlug/:examSlug/questions/:questionId/edit` | `features/editor/QuestionEditor` | Edit a question. |
| `/import` | `features/imports/Imports` | List of imports and the upload. |
| `/import/:jobId` | `features/imports/ImportJob` | One import: details, progress, review, commit. |
| `/review` | `features/review/ExamMaintenance` | Maintainers' hub, tab in the query string. |
| `/flags` | `features/review/MyFlags` | The person's own flags and answers. |
| `/settings` | `features/account/Settings` | Appearance, preferences, connected assistants. |
| `/admin` | `features/admin/Admin` | Admins only; others see "Only admins can open the admin page." |
| `/voice` | `features/voice/VoicePractice` | Voice practice prototype, admins only. |
| `/panel` | redirect | Goes to `/admin` (an old address). |
| anything else | message | "Page not found." |

The paths are matched in order of specificity by React Router, so `/import` and `/review` win over `/:providerSlug`; a provider can therefore never use those slugs.

## Tests

Vitest runs `*.test.js` and `*.test.jsx` files that sit next to the code they test. Run all of them with `docker compose exec frontend npm test`. `architecture.test.js` reads every source file, resolves its relative imports and fails on an import that breaks the rules above (and on a stray file at the top level).
