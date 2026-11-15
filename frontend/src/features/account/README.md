# Account feature

## Purpose

Signing in and the person's own settings: the sign-in screen for each authentication mode, the Settings page (theme, practice defaults, link to Exam maintenance, assistants connected over MCP, account summary).

## Where it fits

A feature folder of the frontend. It imports only `shared/` (`auth` session, `swaAuth`, `useAction`, `useTheme`, `Segmented`, `Switch`, `PageTitle`, `ConfirmDialog`, `Status`, `useFetch`, `api`, `analytics`, `format`, `pagination`). It imports no other feature. `Settings` is routed at `/settings` (`app/App.jsx`). `Login` has no route: `App` shows it instead of every route while the session says nobody is signed in (`user === null`).

## Files

| File | What it does |
|------|--------------|
| `Login.jsx` | The sign-in screen for the server's `auth_mode`: Static Web App link (`swa`), server-side Entra link (`entra`), username and password form (`local`), both of the last two (`both`); a "Can't reach the server" state with retry. |
| `Settings.jsx` | Settings page: colour theme (Auto, Dark, Light), page size and the three switches (verified only, show solutions at once, remember progress), maintenance link with the waiting count, assistants, account text. |
| `settingsHelp.js` | The text behind the "?" next to "Remember my progress and exam history". |
| `ConnectedAssistants.jsx` | The Assistants card: the connector address of the MCP server to copy, the list of connected assistants and a confirmed Disconnect. Hidden when the API reports no connector address. |

## How it works

- Auth modes: the page reads `auth_mode` from `GET /api/auth/config/` in `shared/session/auth.jsx`. With `swa` the sign-in is a plain link to `/.auth/login/aad`; Static Web Apps then sends the identity in a header and the app reads the name from `/.auth/me`. With `entra` the link goes to `/api/auth/entra/login/` and an `auth_error` query parameter from a failed round trip is shown once. With `local` the form posts to `/api/auth/login/`.
- Preferences are saved on every change with `PATCH /api/auth/preferences/` (`page_size`, `verified_only`, `reveal_solutions`, `track_progress`) and updated in the session; the practice and exam-mode features read them. Turning off remembered progress stops answers and exam attempts from being stored.
- The theme choice is handled by `shared/hooks/useTheme.js`: Auto follows the system setting and, like Dark and Light, is remembered in the browser only.
- Assistants: `GET /api/auth/assistants/` returns the connector URL and connections; `DELETE /api/auth/assistants/<id>/` disconnects one.

## Interfaces

Calls `GET /api/auth/config/`, `POST /api/auth/login/`, `POST /api/auth/logout/`, `PATCH /api/auth/preferences/`, `GET` and `DELETE /api/auth/assistants/`. Analytics event `assistant_disconnected`.

## Related

- The app bar's user menu (`app/UserMenu.jsx`) links to Settings, My flags, Exam maintenance, Import and, for admins, Admin and Voice practice.
- The signed-in user, `auth_mode`, preferences and badge counts are held by `shared/session/auth.jsx`, not by this feature.

## Tests

This feature has no Vitest files of its own; the theme and sign-in helpers are tested in `frontend/src/shared/lib` (`theme.test.js`, `swaAuth.test.js`, `authStart.test.js`). Run `docker compose exec frontend npm test`. UI checks: `frontend/uicheck/run.sh mobile` (settings at phone width) and the sign-in used by every check (local mode).

## Gotchas

- Static Web Apps drops `Set-Cookie` from API responses, so behind it the app has no session cookie at all; the identity is the header from the Static Web App.
- Sign-in with Microsoft can only be tried by a person in a browser (MFA); the automated checks use local mode.
