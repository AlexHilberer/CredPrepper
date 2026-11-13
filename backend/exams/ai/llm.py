"""Chat client for the import pipeline: images, strict JSON-schema answers, retries, pacing and token counts."""

import base64
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass
from urllib.parse import quote

from django.conf import settings

from exams.ai import auth, backoff, tracing

logger = logging.getLogger(__name__)

API_VERSION = "2025-04-01-preview"
ATTEMPTS = 5
TIMEOUT = 300
MAX_WAIT = 60
WINDOW_SECONDS = 60
FAKE = "fake"
FAKE_HANDLER = None  # tests set this to a function (system, parts, schema) -> dict


class LlmError(Exception):
    pass


@dataclass
class Usage:
    prompt: int = 0
    completion: int = 0

    def add(self, other):
        self.prompt += other.prompt
        self.completion += other.completion


class Pacer:
    """Keeps the tokens started within the last minute under a limit shared by all threads of the process."""

    def __init__(self, tokens_per_minute):
        self.limit, self.events, self.lock = tokens_per_minute, deque(), threading.Lock()

    def acquire(self, tokens):
        while True:
            with self.lock:
                now = time.monotonic()
                while self.events and now - self.events[0][0] > WINDOW_SECONDS:
                    self.events.popleft()
                used = sum(count for _, count in self.events)
                if not self.events or used + tokens <= self.limit:
                    self.events.append((now, tokens))
                    return
                wait = WINDOW_SECONDS - (now - self.events[0][0])
            time.sleep(max(wait, 0.05))


_pacer = None


def pacer():
    global _pacer
    if _pacer is None or _pacer.limit != settings.FOUNDRY_CHAT_TOKENS_PER_MINUTE:
        _pacer = Pacer(settings.FOUNDRY_CHAT_TOKENS_PER_MINUTE)
    return _pacer


def text_part(text):
    return {"type": "text", "text": text}


def image_part(data, mime="image/jpeg"):
    return {
        "type": "image_url",
        "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}", "detail": "high"},
    }


def estimate_tokens(system, parts, shots=()):
    """A rough input size: 4 characters per token for text and about 3,500 per image."""
    return (
        len(system) // 4
        + sum(
            3500 if part["type"] == "image_url" else len(part["text"]) // 4
            for part in [*parts, *(part for shot_parts, _ in shots for part in shot_parts)]
        )
        + sum(len(json.dumps(answer)) // 4 for _, answer in shots)
    )


def wait_time(error, attempt):
    try:
        wait = float(error.headers.get("Retry-After")) if isinstance(error, urllib.error.HTTPError) else 2**attempt
    except (TypeError, ValueError):
        wait = 2**attempt
    return min(max(wait, 1), MAX_WAIT)


def request_body(system, parts, schema, effort, max_output, shots=()):
    messages = [{"role": "developer", "content": system}]
    for shot_parts, shot_answer in shots:
        messages += [
            {"role": "user", "content": shot_parts},
            {"role": "assistant", "content": json.dumps(shot_answer, ensure_ascii=False)},
        ]
    body = {
        "messages": messages + [{"role": "user", "content": parts}],
        "max_completion_tokens": max_output,
        "reasoning_effort": effort,
    }
    body["response_format"] = {
        "type": "json_schema",
        "json_schema": {"name": "answer", "strict": True, "schema": schema},
    }
    return body


def post(deployment, body, attempts=ATTEMPTS, timeout=TIMEOUT):
    url = f"{settings.FOUNDRY_ENDPOINT.rstrip('/')}/openai/deployments/{quote(deployment)}/chat/completions?api-version={API_VERSION}"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        method="POST",
        headers=auth.headers(),
    )
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise LlmError(
                    f"The model rejected the request (HTTP {error.code}): {error.read().decode(errors='replace')[:300]}"
                ) from error
            failure = error
        except (urllib.error.URLError, OSError, ValueError) as error:
            failure = error
        if attempt == attempts:
            raise LlmError(f"The model did not answer after {attempts} attempts: {failure}") from failure
        time.sleep(min(backoff.with_jitter(wait_time(failure, attempt), MAX_WAIT), timeout))


def chat(
    system, parts, schema, deployment=None, effort="low", max_output=16000, shots=(), attempts=ATTEMPTS, timeout=TIMEOUT
):
    """(answer matching `schema`, Usage); raises LlmError."""
    if settings.FOUNDRY_ENDPOINT == FAKE:
        if FAKE_HANDLER is None:
            raise LlmError("No fake model handler is set.")
        return FAKE_HANDLER(system, parts, schema), Usage(estimate_tokens(system, parts), 100)
    if not settings.FOUNDRY_ENDPOINT:
        raise LlmError("The model is not configured: set FOUNDRY_ENDPOINT.")
    pacer().acquire(estimate_tokens(system, parts, shots) + max_output // 4)
    model = deployment or settings.FOUNDRY_PDF_DEPLOYMENT
    with tracing.span(f"chat {model}", **{"gen_ai.operation.name": "chat", "gen_ai.request.model": model}) as current:
        answer = post(model, request_body(system, parts, schema, effort, max_output, shots), attempts, timeout)
        try:
            choice = answer["choices"][0]
            if choice.get("finish_reason") == "length":
                raise LlmError("The answer was cut off; use fewer pages per window.")
            usage = Usage(answer["usage"]["prompt_tokens"], answer["usage"]["completion_tokens"])
            tracing.record_usage(current, usage)
            return json.loads(choice["message"]["content"]), usage
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise LlmError(f"The model returned an unreadable answer: {error!r}") from error
