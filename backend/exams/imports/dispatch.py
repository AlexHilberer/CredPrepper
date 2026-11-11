"""Hands an import-requests queue message to the import hosted agent as a background response."""

import json
from functools import lru_cache
from urllib.request import Request, urlopen

from django.conf import settings

SCOPE = "https://ai.azure.com/.default"
TIMEOUT_SECONDS = 60


@lru_cache(maxsize=1)
def credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential(managed_identity_client_id=settings.AZURE_CLIENT_ID or None)


def send(content):
    """Post one message; any failure raises, so the queue trigger retries and then poisons the message."""
    if not settings.IMPORT_AGENT_URL:
        raise RuntimeError("IMPORT_AGENT_URL is not set")
    request = Request(
        settings.IMPORT_AGENT_URL,
        data=json.dumps({"input": content, "store": True, "background": True}).encode(),
        headers={"Authorization": f"Bearer {credential().get_token(SCOPE).token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        if response.status >= 300:
            raise RuntimeError(f"The import agent answered {response.status}")
