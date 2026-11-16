# accounts

## Purpose

Who the caller is and what they may do: users stored in the `users` table, the four sign-in modes, the service token the PDF workers use, per-user preferences, user administration, and the permission rules every other area asks.

## Where it fits

Third layer of `backend/exams/`, beside `ai`. It may import `core` and `store` only (`permissions.py` uses `store.catalog` to list the exams a maintainer looks after). Everything above imports it, mainly `permissions.Permissions`, `IsAppAdmin` and `require_maintainer` in the views of `catalog`, `questions`, `practice`, `imports`, `exports`, `admin_api` and `media`; `config/settings.py` loads `identity.UserMiddleware`, `identity.UserAuthentication` and `identity.Anonymous`. The separate `mcp_server/` package reuses the sign-in helpers. Its endpoints are in `urls.py`, included by `exams/urls.py`.

## Files

| File | What it does |
|------|--------------|
| `activity.py` | `mark_seen` and `record_activity`: write `last_seen_at` at most every 15 minutes, touching only that field. |
| `auth_views.py` | Endpoints for config, CSRF cookie, login, logout, the current session (`/me`), display name and preferences. |
| `admin_promotion.py` | `promotes_to_admin(oid, email)`: the admin list check shared by the Entra and Static Web Apps sign-ins. |
| `quota.py` | `consume(user, kind)`: counts one use against the person's daily quota (table `quotas`) and raises a 429 when it is used up. |
| `entra.py` | Server-side Microsoft sign-in with msal (login redirect and callback), registering or updating the user. |
| `identity.py` | `UserMiddleware` (sets `request.user`), the service token user, `UserAuthentication` (CSRF or guard header), `Anonymous`, `login_required`. |
| `local_auth.py` | Password sign-in: create a local user, check a password, log in and out of the signed-cookie session. |
| `permissions.py` | `Permissions` (the rules, incl. `require_any_maintained`), `require_maintainer`, `require_admin`, `IsAppAdmin`, `AdminOnlyForWrites`. |
| `preferences.py` | The allowed preferences and their defaults, and validation of changes. |
| `swa.py` | Reads the Static Web Apps identity header and turns it into a user. |
| `urls.py` | The routes of this area (`auth/...` and `users/...`). |
| `user_admin.py` | Admin endpoints to list users, change a role or maintained exams, and delete a user (`load_user` gives the user or a 404). |
| `user_cleanup.py` | What deleting a user removes, and when it is refused. |

## How it works

- **Request flow.** `UserMiddleware` first checks the service token (`Authorization: Bearer <EXPORT_SERVICE_TOKEN>`, compared in constant time). A matching token gives the `ServiceUser` (role admin) but only for GET and HEAD and for `POST /api/admin/exports/refresh/`; it also skips CSRF. Otherwise `request.user` is a lazy `load_user`: in `swa` mode `swa_user(request)`, in the other modes the user whose id is in the signed-cookie session (`user_id`). Nobody found gives `Anonymous`. DRF's default permission is `IsAuthenticated`, so the whole API needs a login; only `/api/auth/config/`, `/api/auth/csrf/`, `/api/auth/login/`, the Entra login and callback, and the health check are open.
- **Auth modes** (`AUTH_MODE`, default `local`):
  - `local`: username and password; the users come from `.env` (`ensure_users` creates or updates them at every start with `local_auth.create_local_user`). Sessions are signed cookies (no database); `CsrfView` sets the CSRF cookie and the login view is CSRF protected.
  - `entra`: msal authorization-code flow in `entra.py` for local use against the real tenant. The first sign-in registers the person as `user` (id = the Entra object id, username = email unless taken); admins listed in `ENTRA_ADMIN_OIDS` (or, when that is empty, `ENTRA_ADMIN_EMAILS`) become admin and are never demoted. Password login answers 403.
  - `both`: the two above side by side.
  - `swa`: Azure. The Static Web App signs people in and passes the base64 `x-ms-client-principal` header; `swa.swa_user` accepts only the `aad` provider with a user id and email, registers the first sign-in as `user` (id `swa-<userId>`), promotes by the same admin lists (the `userId` is the object id compared with `ENTRA_ADMIN_OIDS`), and records activity. The header is trusted only because the Function accepts requests from the Static Web App alone. Static Web Apps drops `Set-Cookie` from API responses, so there are no cookies: unsafe requests must carry `X-Requested-With: CertPrepper` (a cross-site form cannot send it) instead of a CSRF token. The header has no name, so the frontend reads it from `/.auth/me` and calls `PATCH /api/auth/profile/`.
- **Roles and rules** (`Permissions`, one object per user). Roles are `user`, `maintainer`, `admin`.
  - Saving `pinned_exams` drops slugs of exams that no longer exist before the cap of 50 is checked.
  - Admins maintain every exam; a maintainer maintains the slugs in `User.maintained_exams`; `can_maintain(exam)` is that test.
  - `can_edit_question`: a maintainer of the exam, or the creator (by username) while the question is Unverified.
  - `require_maintainer` raises 403; `IsAppAdmin` guards admin-only endpoints; `AdminOnlyForWrites` leaves list views open and makes POST admin-only.
  - Other rules (verify, delete, retire = maintainers; delete exams and providers, restore, purge = admins) are applied in the views using these helpers.
- **Preferences.** `page_size` (25, 1, 5, 10, 50), `verified_only`, `reveal_solutions`, `track_progress`; the first value is the default and unknown keys or values give a 400.
- **Deleting a user.** `DELETE /api/users/<id>/` (admin) is refused for yourself and while the person has an import in progress. It removes the account first, then their progress, exam attempts and MCP tokens. Questions, flags, panels and finished imports stay. With Microsoft sign-in the person is registered again as a plain user on their next request.
- **Last seen.** Sign-in and requests set `last_seen_at`, throttled to 15 minutes so a busy session does not write on every request.

## Interfaces

- Endpoints (under `/api/`): `GET auth/config/`, `GET auth/csrf/`, `POST auth/login/`, `POST auth/logout/`, `GET auth/me/`, `PATCH auth/profile/` (display name, 1 to 150 characters), `PATCH auth/preferences/`, `GET auth/entra/login/`, `GET auth/entra/callback/`, `GET users/` and `PATCH` or `DELETE users/<id>/` (admin). `/me` returns `username, display_name, role, is_admin, maintained_exams, review_count, preferences`.
- Environment: `AUTH_MODE`, `PUBLIC_URL`, `EXPORT_SERVICE_TOKEN`, `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID`, `ENTRA_BACKEND_CLIENT_SECRET`, `ENTRA_ADMIN_OIDS` and `ENTRA_ADMIN_EMAILS` (comma separated; when OIDS is set it alone decides and emails are ignored with a one-time warning, because an email is a mutable claim; with only emails promotion works as before and a warning says it is weaker); `entra` and `both` fail at start without the first three.
- Table `users` (partition `u`).
- Quotas: `[quotas]` in `system.toml` gives each kind (`helper_turns`, `voice_turns`, `submissions`, `uploads`, `import_starts`, `export_builds`) a limit per person and UTC day, kept in table `quotas` (partition = user id, row = `<day>:<kind>`, ETag increments). Admins are exempt, maintainers count like users. Exceeding it is a 429 "Daily limit for <thing> reached (N). It resets at midnight UTC.". Question submissions only exist for questions (panels are changed by maintainers only). The voice endpoint is admin-only, so its limit never applies today. When a kind's first row of a day is counted, that person's rows older than two days are deleted (best effort, a failure is only logged).

## Tests

`backend/exams/tests/accounts/` (quotas per endpoint, auth, Entra with msal mocked, permissions, preferences, Static Web Apps, `ensure_users`).

```
docker compose exec backend python manage.py test --parallel 4 exams.tests.accounts
```

## Gotchas

- Behind Static Web Apps never rely on cookies or CSRF tokens; the guard header is the only protection for unsafe requests.
- Entra sign-in itself can only be tried in a browser (MFA); tests mock msal.
- The Entra app registration is shared with other apps: only append this app's callback URIs, never replace the list.
- Role changes made while a user is active are kept because activity writes touch only `last_seen_at`.
