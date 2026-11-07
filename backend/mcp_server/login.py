"""The pages behind /authorize: the person signs in (Microsoft Entra; a password form in development),
must already be a CertPrepper user, and is asked to allow the app.
"""

import hashlib
import secrets
from urllib.parse import urlparse

from django.conf import settings
from mcp.server.auth.provider import construct_redirect_uri
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, RedirectResponse

from exams.accounts import entra
from exams.accounts.local_auth import authenticate
from exams.store import mcp_vault as vault
from exams.store import users as user_store
from mcp_server import pages
from mcp_server.provider import SIGN_IN_SECONDS

NONCE_COOKIE = "consent_nonce"


def find_person(email):
    """The CertPrepper user with this address (the web app registers a person at their first sign-in;
    nobody is created here).
    """
    wanted = (email or "").strip().lower()
    if not wanted:
        return None
    return next(
        (user for user in user_store.list_users() if wanted in (user.email.lower(), user.username.lower())), None
    )


def nonce_cookie(nonce, is_secure):
    return f"{NONCE_COOKIE}={nonce}; Path=/oauth; HttpOnly; SameSite=Strict; Max-Age={SIGN_IN_SECONDS}" + (
        "; Secure" if is_secure else ""
    )


def register_routes(server, provider, identity):
    """Adds the sign-in routes to `server`; `identity` is "entra" (production) or "local" (development and tests)."""
    is_secure = provider.public_url.startswith("https://")

    async def ask_consent(authorize_state, person):
        pending = await run_in_threadpool(vault.fetch, vault.STATES, authorize_state)
        client = await provider.get_client(pending["client_id"]) if pending else None
        if pending is None or client is None:
            return pages.refusal("The sign-in expired. Start again from the assistant.")
        token, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        await run_in_threadpool(
            vault.put,
            vault.STATES,
            token,
            {
                "kind": "consent",
                "authorize_state": authorize_state,
                "user": person.id,
                "nonce": hashlib.sha256(nonce.encode()).hexdigest(),
            },
            SIGN_IN_SECONDS,
        )
        host = urlparse(pending["params"]["redirect_uri"]).netloc
        return pages.consent(
            person.display_name or person.username,
            client.client_name or "An app",
            host,
            token,
            nonce_cookie(nonce, is_secure),
        )

    @server.custom_route("/health", methods=["GET"])
    async def health(request):
        return JSONResponse({"status": "ok"})

    @server.custom_route("/oauth/login", methods=["GET"])
    async def login(request):
        state = request.query_params.get("state", "")
        pending = await run_in_threadpool(vault.fetch, vault.STATES, state)
        if pending is None or pending["kind"] != "authorize":
            return pages.refusal("The sign-in expired. Start again from the assistant.")
        if identity == "local":
            return pages.password_form(state)
        flow = entra.build_client().initiate_auth_code_flow(
            scopes=[], redirect_uri=f"{provider.public_url}/oauth/callback"
        )
        await run_in_threadpool(
            vault.put,
            vault.STATES,
            flow["state"],
            {"kind": "entra_flow", "flow": flow, "authorize_state": state},
            SIGN_IN_SECONDS,
        )
        return RedirectResponse(flow["auth_uri"], status_code=302)

    @server.custom_route("/oauth/login/local", methods=["POST"])
    async def login_local(request):
        if identity != "local":
            return pages.refusal("Password sign-in is not available.", 404)
        form = await request.form()
        state = str(form.get("state", ""))
        person = await run_in_threadpool(authenticate, form.get("username"), form.get("password"))
        if person is None:
            return pages.password_form(state, "That username and password do not match.")
        return await ask_consent(state, person)

    @server.custom_route("/oauth/callback", methods=["GET"])
    async def callback(request):
        if identity != "entra":
            return pages.refusal("Microsoft sign-in is not available.", 404)
        flow = await run_in_threadpool(vault.take, vault.STATES, request.query_params.get("state", ""))
        if flow is None or flow["kind"] != "entra_flow":
            return pages.refusal("The sign-in expired. Start again from the assistant.")
        try:
            result = await run_in_threadpool(
                entra.build_client().acquire_token_by_auth_code_flow, flow["flow"], dict(request.query_params)
            )
        except ValueError:
            return pages.refusal("The sign-in response did not match the request. Start again from the assistant.")
        claims = result.get("id_token_claims") or {}
        if claims.get("tid") != settings.ENTRA_TENANT_ID:
            return pages.refusal(
                "This Microsoft account does not belong to the organisation that runs CertPrepper.", 403
            )
        person = await run_in_threadpool(find_person, entra.email_of(claims))
        if person is None:
            return pages.refusal(
                "There is no CertPrepper account for this address yet. Sign in to CertPrepper on "
                "the web once, then connect the assistant again.",
                403,
            )
        return await ask_consent(flow["authorize_state"], person)

    @server.custom_route("/oauth/consent", methods=["POST"])
    async def consent(request):
        form = await request.form()
        record = await run_in_threadpool(vault.take, vault.STATES, str(form.get("consent", "")))
        nonce = request.cookies.get(NONCE_COOKIE, "")
        if (
            record is None
            or record["kind"] != "consent"
            or not nonce
            or not secrets.compare_digest(hashlib.sha256(nonce.encode()).hexdigest(), record["nonce"])
        ):
            return pages.refusal("This page expired or was not opened in this browser. Start again from the assistant.")
        if form.get("decision") != "allow":
            pending = await run_in_threadpool(vault.take, vault.STATES, record["authorize_state"])
            if pending is None:
                return pages.refusal("The sign-in expired. Start again from the assistant.")
            params = pending["params"]
            return RedirectResponse(
                construct_redirect_uri(params["redirect_uri"], error="access_denied", state=params["state"]),
                status_code=302,
            )
        person = await run_in_threadpool(user_store.get_user, record["user"])
        code, params = await provider.issue_code(record["authorize_state"], person.id) if person else (None, None)
        if code is None:
            return pages.refusal("The sign-in expired. Start again from the assistant.")
        return RedirectResponse(
            construct_redirect_uri(params["redirect_uri"], code=code, state=params["state"]), status_code=302
        )
