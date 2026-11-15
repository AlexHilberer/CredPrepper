"""Rate limit of the open app registration (`POST /register`), kept in the quotas table so every replica shares it."""

import re

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from config.system_config import setting
from exams.core.clock import utc_now
from exams.store import quotas

PER_IP = setting("assistant", "registrations_per_ip_per_hour")
PER_DAY = setting("assistant", "registrations_per_day")
UNSAFE_KEY = re.compile(r"[^A-Za-z0-9.:_-]")


def caller_of(scope):
    """The address the Container App's proxy appended last to X-Forwarded-For (earlier entries come from the caller)."""
    headers = dict(scope["headers"])
    forwarded = headers.get(b"x-forwarded-for", b"").decode("latin-1").split(",")[-1].strip()
    address = forwarded or (scope["client"][0] if scope.get("client") else "unknown")
    if address.count(":") == 1:
        address = address.split(":")[0]
    return UNSAFE_KEY.sub("_", address)[:64] or "unknown"


async def is_allowed(scope):
    now = utc_now()
    return (
        await run_in_threadpool(quotas.increment, f"mcp-ip:{caller_of(scope)}", now.strftime("%Y-%m-%dT%H"), "register", PER_IP)
        is not None
        and await run_in_threadpool(quotas.increment, "mcp-all", now.strftime("%Y-%m-%d"), "register", PER_DAY) is not None
    )


class RegistrationLimit:
    """ASGI middleware: a registration over the per-address or the daily limit is answered with 429."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/register":
            if not await is_allowed(scope):
                refusal = JSONResponse(
                    {"error": "temporarily_unavailable", "error_description": "Too many registrations; try again later."},
                    status_code=429,
                    headers={"Retry-After": "3600"},
                )
                return await refusal(scope, receive, send)
        await self.app(scope, receive, send)
