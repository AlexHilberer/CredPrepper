# Restructure

The code was regrouped into areas with one direction of dependencies. Behaviour did not change: same URLs, tables, blob paths, queue messages, environment variables and management command names.

## Going back

The last commit before the restructure is `7d7325498290d619a7039c571d78f3c35e27b205` (the tag `pre-restructure`, on `main`).

- Look at the old layout: `git checkout pre-restructure`
- Throw the restructure away on a branch: `git switch -c old-layout pre-restructure`
- After a merge, undo it with `git revert -m 1 <merge commit>`

## Backend (`backend/exams/`)

A package may import only from the ones above it: `core` → `store` → `ai`, `accounts` → `catalog` → `questions` → `practice`, `imports`, `exports`, `admin_api` → `assistants` → `media` → `urls.py`. `management/`, `backup/` and `tests/` are tooling on top; `mcp_server/` is a separate package. `tests/architecture/test_layers.py` fails on an upward import.

Tests mirror the areas: `tests/<area>/`, with `support.py`, `pdf_samples.py` and `fixtures/` shared.

## Frontend (`frontend/src/`)

`shared/` ← `domain/` ← `features/<name>/` ← `app/` and `main.jsx`; no feature imports another, except that `editor` and `imports` use `question-form`. `src/architecture.test.js` checks it. Styles follow the same groups; their order is fixed in `styles/index.js`.

## Checked

Backend, frontend and exporter suites, ruff and Prettier, every `frontend/uicheck` script, 44 screenshots in light and dark compared with the old layout, the route list, and local builds of the extractor and mcp images. The importer image builds only with `exam_questions/` in its context (it is in `.dockerignore`); not built locally. Nothing was deployed to Azure.
