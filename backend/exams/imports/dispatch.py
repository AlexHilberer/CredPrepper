"""Hands a queue message to a hosted agent (import or verify) as a background response."""

import json
from urllib.request import Request, urlopen

from django.conf import settings

from exams.ai.auth import credential

SCOPE = "https://ai.azure.com/.default"
TIMEOUT_SECONDS = 60


def send(content, url=None):
    """Post one message (to the import agent unless `url` names another); any failure raises, so the queue
    trigger retries and then poisons the message.
    """
    url = url or settings.IMPORT_AGENT_URL
    if not url:
        raise RuntimeError("The agent URL is not set")
    request = Request(
        url,
        data=json.dumps({"input": content, "store": True, "background": True}).encode(),
        headers={"Authorization": f"Bearer {credential().get_token(SCOPE).token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        if response.status >= 300:
            raise RuntimeError(f"The agent answered {response.status}")
