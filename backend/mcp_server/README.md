# MCP server

## Purpose

A server for the Model Context Protocol that lets an AI assistant (a chat app) practise certification questions with a person: list exams, show where they stand, read one question at a time, check the answer and save the progress as that person. It is a separate web application from the Django API, with its own OAuth 2.1 authorisation server so that an assistant can be connected by the person without sharing a password.

## Where it fits

A separate top-level package next to `config` and `exams`; it is not part of the layered `exams` app. It may use `core`, `store`, `ai`, `accounts`, `catalog`, `questions`, `practice` and `assistants`; in practice it uses `exams.assistants.mcp_data.service` for all practice logic, `exams.store.mcp_vault` and `users` for storage, and `exams.accounts` (`entra`, `local_auth`) for sign-in. It needs the `mcp` and `uvicorn` packages (`backend/requirements-mcp.txt`): the dev image installs them, the Function, importer and extractor images do not. Nothing imports it.

## Files

| File | What it does |
|------|--------------|
| `app.py` | `build_app`: the MCP server with its OAuth settings, tools, sign-in routes and DNS-rebinding protection, as one ASGI app (streamable HTTP at `/mcp`, stateless, JSON responses). |
| `asgi.py` | The uvicorn entry point: sets up Django, then `application = build_app()`. |
| `limits.py` | `RegistrationLimit`: ASGI middleware that answers `POST /register` with 429 over the per-address and daily limits. |
| `provider.py` | The OAuth authorisation server: dynamic client registration, authorisation codes, access and refresh tokens, revocation. |
| `login.py` | The routes of the sign-in flow: `/oauth/login`, `/oauth/login/local`, `/oauth/callback`, `/oauth/consent`, and `/health`. |
| `pages.py` | The small HTML pages a person sees: development sign-in, the consent page, and refusals. |
| `tools.py` | The five tools an assistant gets, each acting as the signed-in person. |

`instructions.md` (not a source file, so not in the table) is runtime content, not documentation: the system instructions sent to every connected assistant, which describe how to run a practice session. Edit it to change the assistant's behaviour.

## How it works

**Connecting an assistant.** The app registers itself (RFC 7591 dynamic registration; redirect addresses must be https or on `localhost`, `127.0.0.1` or `[::1]`; at most `max_clients` = 500). It sends the person to `/authorize` with PKCE and a `resource` that must be this server's `/mcp` URL; the only scope is `practice`. `provider.authorize` stores a pending state and sends the person to `/oauth/login`. There they sign in with Microsoft Entra (the msal server-side flow of the web app, callback `<mcp url>/oauth/callback`; the tenant must match `ENTRA_TENANT_ID`) or, with `MCP_IDENTITY=local`, with a local password. Nobody is created here: the person must already have signed in to the web app once. A consent page then names the app, where it will be sent back to, and what it may do (list exams, show questions, check answers, save progress) and needs an explicit Allow. The consent form is tied to the browser by a hashed nonce in a `SameSite=Strict` cookie, and each state is single use.

**Tokens.** After consent the server issues a one-time authorisation code (valid `code_seconds` = 300) and exchanges it for an access token (`access_token_seconds` = 3600) and a refresh token (`refresh_token_days` = 30). Refreshing consumes the old refresh token and cannot widen the scope. Revoking one token removes the person's whole connection with that app. A registered app that never gets tokens is forgotten after `unused_client_seconds` (7 days); one that did stays as long as its refresh tokens can live. Tokens are validated against the resource, so a token for another server is useless here.

**Storage.** Tables `mcpclients` (registered apps), `mcpstates` (pending sign-ins and consents), `mcpcodes` and `mcptokens`, all partition `p`, accessed through `exams/store/mcp_vault.py`. Codes and tokens are stored as SHA-256 digests, so a leaked table gives nobody access, and every record has an expiry that is checked on read. The tables are not backed up. Registration is rate limited in `limits.py` with counters in table `quotas` (shared by all replicas): `registrations_per_ip_per_hour` per address (the last `X-Forwarded-For` entry, which the Container App proxy appends) and `registrations_per_day` overall, both in `[assistant]`. Client secrets are stored in plain text on purpose: the SDK compares the stored secret with the one sent to `/token` (already in constant time), so a hash would break token exchange. The consent page shows the redirect host prominently.

**Tools** (`tools.py`): `list_exams(query)`, `get_exam(exam)`, `next_question(exam, areas, focus)`, `repeat_question(question_token)` and `check_answer(question_token, answer)`. Each call looks up the person from the access token (a deleted person gets a "connect again" error) and runs the service call in a thread pool. Questions come without answers or explanations; up to `max_pictures` (4) pictures under `max_picture_kb` (1,536) are sent as images, others are only mentioned. The instructions require one question per `next_question` call.

**Running.** Locally: compose service `mcp` on port 8001 (`uvicorn mcp_server.asgi:application`, `MCP_IDENTITY=local`). In Azure: a Container App built from `deploy/mcp.Dockerfile` (`deploy/terraform/mcp.tf`), external ingress on port 8001, scale to zero, its own managed identity, `MCP_PUBLIC_URL` and `MCP_IDENTITY=entra`; `deploy/scripts/entra_redirect.sh` appends `<mcp url>/oauth/callback` to the Entra app registration.

## Interfaces

- MCP endpoint `POST <MCP_PUBLIC_URL>/mcp` (bearer token); OAuth metadata and `/authorize`, `/token`, `/register`, `/revoke` come from the MCP SDK; the custom routes are in `login.py`.
- Environment: `MCP_PUBLIC_URL` (required), `MCP_IDENTITY` (`entra` default or `local`), `MCP_ALLOWED_ORIGINS` (comma list), `ENTRA_TENANT_ID` and the Entra client settings, plus the storage settings.
- Settings `[assistant]` in `backend/config/system.toml`.
- A person lists and disconnects their assistants in the web app (Settings, Assistants): see [../exams/assistants/mcp_data/README.md](../exams/assistants/mcp_data/README.md).

## Tests

`backend/exams/tests/assistants/test_mcp_server.py` (needs the `mcp` package and Azurite). Run `docker compose exec backend python manage.py test exams.tests.assistants --parallel 4`.

## Gotchas

- `X-Forwarded-For` is trusted only through its last entry; behind another proxy the address would be the proxy's and all callers would share one limit.
- The identity of the server has `Storage Table Data Contributor` on the whole account; scoping it by role condition was not tried because a wrong condition would stop the server.
- The user's plan blocks MCP connectors in some chat apps, so the server was not tried with a real client.
- Entra sign-in can only be tried by a person in a browser (MFA); tests use `MCP_IDENTITY=local` and mock msal.
