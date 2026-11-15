# Frontend

## Purpose

The CertPrepper web app: a Vite and React 18 single-page app written in plain JavaScript (no TypeScript). People practise certification exams, sit timed exam mode, review and edit questions, import question banks and administer the catalogue. It only talks to the Django API under `/api/`; it has no backend of its own.

## Where it fits

The browser loads this app from the Vite dev server (compose service `frontend`, port 5173) or, in Azure, from a Static Web App. The Static Web App also signs people in and forwards `/api` calls to the Django Function. The code lives in [src/](src/README.md); browser checks that drive the real screens are in [uicheck/](uicheck/README.md).

## Files

| File | What it does |
|------|--------------|
| `package.json` | Scripts, dependencies and dev dependencies (see "How it works"). |
| `vite.config.js` | Vite config: the React plugin, file polling for Docker bind mounts, and the dev proxy to the backend. |
| `index.html` | The single HTML page: sets the colour theme before first paint, loads the Google fonts and mounts `src/main.jsx` into `#root`. |
| `Dockerfile` | Dev image (node 20): `npm ci`, copy the sources and run the dev server on 0.0.0.0:5173. |
| `.prettierrc.json` | Prettier settings: 120 columns, single quotes, semicolons, trailing commas, no parentheses around a single arrow argument. |
| `public/` | Files copied as they are into the build: `favicon.svg`, `staticwebapp.config.json` and `certprepper-questions-example.zip` (the sample bank linked from the import page). |

## How it works

- Scripts (`package.json`): `npm run dev` starts Vite, `npm run build` writes the production bundle to `dist/`, `npm test` runs Vitest once (`vitest run`).
- Runtime dependencies: `react`, `react-dom`, `react-router-dom` (routing), `marked` and `dompurify` (safe Markdown), `@microsoft/applicationinsights-web` (page views and errors, loaded only when a connection string was built in). Dev: `vite`, `@vitejs/plugin-react`, `vitest`, `jsdom` (DOM for `RichText.test.jsx` only, via `// @vitest-environment jsdom`; other tests run in node), `@azure/static-web-apps-cli` (uploads `dist/` on deploy).
- Dev proxy: `vite.config.js` sends `/api`, `/media`, `/uploads` and `/exports` to `BACKEND_URL` (default `http://localhost:8000`). A new backend URL prefix must be added there, otherwise the browser gets `index.html` back instead of JSON.
- Theme bootstrap: the inline script in `index.html` reads `localStorage['theme']` (`light` or `dark`) and falls back to `prefers-color-scheme`, then sets `data-theme` on `<html>`. This avoids a flash of the wrong theme; `shared/hooks/useTheme.js` keeps it in step afterwards.
- `public/staticwebapp.config.json`: the single-page fallback (rewrites to `/index.html`, except `/api/*`, `/.auth/*`, `/assets/*` and static files) the custom Entra sign-in provider and `globalHeaders` (nosniff, frame deny, referrer policy, camera and geolocation off, microphone for this site only; and a `Content-Security-Policy-Report-Only` header). The CSP is report-only: browsers log violations to the console and block nothing. It allows only this site plus Google Fonts and Application Insights, and `script-src` carries the SHA-256 of the inline theme script in `index.html` (editing that script means recomputing the hash). To enforce it, rename the header to `Content-Security-Policy` once the console shows no violations. `__ENTRA_TENANT_ID__` is replaced in `dist/` at deploy time.
- Production build: `deploy/deploy.sh frontend` runs `npm run build` with `VITE_APPINSIGHTS_CONNECTION_STRING` taken from the Terraform output (unset locally, so analytics stay off), fills in the tenant id and uploads `dist/` with the Static Web Apps CLI.
- Dependencies: after editing `package.json`, regenerate the lockfile with `npm install --package-lock-only` in a node:20 container, rebuild the image and recreate the container with `docker compose up -d --force-recreate -V frontend` (the anonymous `node_modules` volume otherwise keeps the old modules).

## Interfaces

- Environment: `BACKEND_URL` (dev proxy target) and `VITE_APPINSIGHTS_CONNECTION_STRING` (build time).
- The app expects the JSON API at `/api/`, images at `/api/media/` and `/api/uploads/`, and PDFs at `/api/exports/`.

## Tests

Vitest tests sit next to the files they test (`*.test.js` and `*.test.jsx`). Run them with `docker compose exec frontend npm test`. `src/architecture.test.js` also checks the import rules between the source folders. Screen-level checks run in a browser through `uicheck/run.sh`.

## Gotchas

- Docker Desktop's file sharing can keep a stale copy of a file that was replaced (new inode, as `sed -i` or atomic-save editors do). Vite polls for changes to cope. If a change still does not show, compare `md5sum` on the host with `docker compose exec frontend md5sum /app/<file>` and rewrite the file in place.
- Format the sources with Prettier 3.3.3 before committing: `docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v "$PWD/frontend":/app -w /app node:20 npx --yes prettier@3.3.3 --write "src/**/*.{js,jsx}" "uicheck/*.js"` (CSS is left as written, one rule per line).
