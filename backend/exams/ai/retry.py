"""One POST that retries HTTP 429/5xx and connection failures, shared by the chat and embedding clients."""

import json
import time
import urllib.error
import urllib.request

from exams.ai import backoff, budget
from exams.ai.budget import BudgetExhausted


def wait_time(error, attempt, base, min_wait, max_wait):
    fallback = base(attempt)
    try:
        wait = float(error.headers.get("Retry-After")) if isinstance(error, urllib.error.HTTPError) else fallback
    except (TypeError, ValueError):
        wait = fallback
    return min(max(wait, min_wait), max_wait)


def post_json(
    url,
    body,
    headers,
    attempts,
    timeout,
    error_cls,
    base,
    max_wait,
    min_wait=0,
    subject="Foundry",
    detail=None,
    budget_cls=BudgetExhausted,
):
    """The response bytes; raises `error_cls`, or `budget_cls` at once when the monthly cost control is used up.
    `base(attempt)` is the wait without a Retry-After header and `detail(error)` adds text to the message of a
    rejected request.
    """
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 429 and budget.is_budget_block(error, error.read().decode(errors="replace")):
                raise budget_cls() from error
            if error.code != 429 and error.code < 500:
                raise error_cls(
                    f"{subject} rejected the request (HTTP {error.code}){detail(error) if detail else ''}"
                ) from error
            failure = error
        except (urllib.error.URLError, OSError) as error:
            failure = error
        if attempt == attempts:
            raise error_cls(f"{subject} did not answer after {attempts} attempts: {failure}") from failure
        time.sleep(backoff.with_jitter(wait_time(failure, attempt, base, min_wait, max_wait), max_wait))
