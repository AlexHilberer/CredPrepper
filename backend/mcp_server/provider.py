"""The OAuth authorisation server of the MCP server: apps register themselves, a person signs in and
allows them, and they get tokens for that person.
"""

import secrets
import time
from urllib.parse import urlparse

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    RegistrationError,
    TokenError,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from starlette.concurrency import run_in_threadpool

from config.system_config import setting
from exams.store import mcp_vault as vault

SCOPE = "practice"
ACCESS_SECONDS = setting("assistant", "access_token_seconds")
UNUSED_CLIENT_SECONDS = setting("assistant", "unused_client_seconds")
REFRESH_SECONDS = setting("assistant", "refresh_token_days") * 86400
CODE_SECONDS = setting("assistant", "code_seconds")
SIGN_IN_SECONDS = setting("assistant", "sign_in_minutes") * 60
MAX_CLIENTS = setting("assistant", "max_clients")
LOOPBACK = ("localhost", "127.0.0.1", "[::1]")


def is_acceptable_redirect(uri):
    """Apps send people back over https, or to a port on their own computer."""
    parsed = urlparse(str(uri))
    return (
        bool(parsed.hostname)
        and not parsed.fragment
        and (parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in LOOPBACK))
    )


class Provider:
    def __init__(self, public_url):
        self.public_url = public_url.rstrip("/")
        self.resource_url = f"{self.public_url}/mcp"

    # --- registered apps -------------------------------------------------------------------

    async def get_client(self, client_id):
        document = await run_in_threadpool(vault.fetch, vault.CLIENTS, client_id)
        return OAuthClientInformationFull(**document["client"]) if document else None

    async def register_client(self, client_info):
        redirects = client_info.redirect_uris or []
        if not redirects or not all(is_acceptable_redirect(uri) for uri in redirects):
            raise RegistrationError(
                "invalid_redirect_uri", "Redirect addresses must use https (or point to this computer)."
            )
        if await run_in_threadpool(vault.count, vault.CLIENTS) >= MAX_CLIENTS:
            raise RegistrationError("invalid_client_metadata", "Too many apps are registered; try again later.")
        await run_in_threadpool(
            vault.put,
            vault.CLIENTS,
            client_info.client_id,
            {"client": client_info.model_dump(mode="json")},
            UNUSED_CLIENT_SECONDS,
        )

    async def keep_client(self, client_id):
        """An app that got tokens stays registered as long as its refresh tokens can live; one that
        never connected expires.
        """
        document = await run_in_threadpool(vault.fetch, vault.CLIENTS, client_id)
        if document:
            await run_in_threadpool(
                vault.put, vault.CLIENTS, client_id, {"client": document["client"]}, REFRESH_SECONDS * 2
            )

    # --- the person signs in and allows the app ---------------------------------------------

    async def authorize(self, client, params: AuthorizationParams):
        if any(scope != SCOPE for scope in params.scopes or []):
            raise AuthorizeError("invalid_scope", f"The only scope is {SCOPE!r}.")
        if params.resource and params.resource.rstrip("/") != self.resource_url:
            raise AuthorizeError("invalid_target", "This server only issues tokens for itself.")
        state = secrets.token_urlsafe(32)
        await run_in_threadpool(
            vault.put,
            vault.STATES,
            state,
            {"kind": "authorize", "client_id": client.client_id, "params": params.model_dump(mode="json")},
            SIGN_IN_SECONDS,
        )
        return f"{self.public_url}/oauth/login?state={state}"

    async def issue_code(self, authorize_state, user_id):
        """Called once the person signed in and said yes: a one-time code for the app's redirect address."""
        pending = await run_in_threadpool(vault.take, vault.STATES, authorize_state)
        if pending is None or pending["kind"] != "authorize":
            return None, None
        params = pending["params"]
        code = secrets.token_urlsafe(32)
        document = AuthorizationCode(
            code=code,
            scopes=params["scopes"] or [SCOPE],
            expires_at=time.time() + CODE_SECONDS,
            client_id=pending["client_id"],
            code_challenge=params["code_challenge"],
            redirect_uri=params["redirect_uri"],
            redirect_uri_provided_explicitly=params["redirect_uri_provided_explicitly"],
            resource=self.resource_url,
            subject=user_id,
        ).model_dump(mode="json")
        await run_in_threadpool(vault.put, vault.CODES, vault.digest(code), document, CODE_SECONDS)
        return code, params

    async def load_authorization_code(self, client, authorization_code):
        document = await run_in_threadpool(vault.fetch, vault.CODES, vault.digest(authorization_code))
        if document is None or document["client_id"] != client.client_id:
            return None
        return AuthorizationCode(**document)

    async def exchange_authorization_code(self, client, authorization_code):
        used = await run_in_threadpool(vault.take, vault.CODES, vault.digest(authorization_code.code))
        if used is None:
            raise TokenError("invalid_grant", "This code was already used or has expired.")
        return await self.issue_tokens(
            client.client_id, authorization_code.subject, authorization_code.scopes, authorization_code.resource
        )

    # --- tokens ---------------------------------------------------------------------------------

    async def issue_tokens(self, client_id, user_id, scopes, resource):
        access, refresh = secrets.token_urlsafe(48), secrets.token_urlsafe(48)
        await self.keep_client(client_id)
        shared = {
            "client_id": client_id,
            "user": user_id,
            "scopes": scopes,
            "resource": resource,
            "created_at": time.time(),
            "last_used": time.time(),
        }
        await run_in_threadpool(
            vault.put,
            vault.TOKENS,
            vault.digest(access),
            {**shared, "kind": "access"},
            ACCESS_SECONDS,
            user=user_id,
            kind="access",
            client=client_id,
        )
        await run_in_threadpool(
            vault.put,
            vault.TOKENS,
            vault.digest(refresh),
            {**shared, "kind": "refresh"},
            REFRESH_SECONDS,
            user=user_id,
            kind="refresh",
            client=client_id,
        )
        return OAuthToken(
            access_token=access,
            token_type="Bearer",
            expires_in=ACCESS_SECONDS,
            scope=" ".join(scopes),
            refresh_token=refresh,
        )

    async def load_access_token(self, token):
        document = await run_in_threadpool(vault.fetch, vault.TOKENS, vault.digest(token))
        if document is None or document["kind"] != "access":
            return None
        return AccessToken(
            token=token,
            client_id=document["client_id"],
            scopes=document["scopes"],
            expires_at=int(document["expires_at"]),
            resource=document.get("resource"),
            subject=document["user"],
            claims={"iss": self.public_url},
        )

    async def load_refresh_token(self, client, refresh_token):
        document = await run_in_threadpool(vault.fetch, vault.TOKENS, vault.digest(refresh_token))
        if document is None or document["kind"] != "refresh" or document["client_id"] != client.client_id:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=document["client_id"],
            scopes=document["scopes"],
            expires_at=int(document["expires_at"]),
            resource=document.get("resource"),
            subject=document["user"],
        )

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        if any(scope not in refresh_token.scopes for scope in scopes):
            raise TokenError("invalid_scope", "A refreshed token cannot have more access than the first one.")
        used = await run_in_threadpool(vault.take, vault.TOKENS, vault.digest(refresh_token.token))
        if used is None:
            raise TokenError("invalid_grant", "This refresh token was already used or has expired.")
        return await self.issue_tokens(
            client.client_id, refresh_token.subject, scopes or refresh_token.scopes, refresh_token.resource
        )

    async def revoke_token(self, token):
        """Revoking one token ends the whole connection: the paired access or refresh token of this
        person and app goes too.
        """
        rows = await run_in_threadpool(
            vault.rows_of,
            vault.TOKENS,
            "user eq @user and client eq @client",
            {"user": token.subject, "client": token.client_id},
        )
        for row in rows:
            await run_in_threadpool(vault.drop, vault.TOKENS, row["row"])
        await run_in_threadpool(vault.drop, vault.TOKENS, vault.digest(token.token))
