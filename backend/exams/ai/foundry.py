import json
import logging
import math
import time
import urllib.error
import urllib.request
import zlib
from urllib.parse import quote

from django.conf import settings

from exams.ai import auth, backoff

logger = logging.getLogger(__name__)

API_VERSION = "2024-10-21"
BATCH_SIZE = 64
ATTEMPTS = 3
TIMEOUT = 10
MAX_WAIT = 20
FAKE = "fake"
FAKE_DIMENSIONS = 256


class EmbeddingUnavailable(Exception):
    pass


def is_enabled():
    return bool(settings.FOUNDRY_ENDPOINT)


def model_name():
    return FAKE if settings.FOUNDRY_ENDPOINT == FAKE else settings.FOUNDRY_EMBEDDINGS_DEPLOYMENT


def fake_embedding(text):
    """A hashed bag of words, so tests and local runs need no Foundry."""
    vector = [0.0] * FAKE_DIMENSIONS
    for word in text.split():
        vector[zlib.crc32(word.encode()) % FAKE_DIMENSIONS] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def wait_time(error, attempt):
    try:
        wait = float(error.headers.get("Retry-After")) if isinstance(error, urllib.error.HTTPError) else attempt
    except (TypeError, ValueError):
        wait = attempt
    return min(max(wait, 0), MAX_WAIT)


def post_batch(texts):
    url = (
        f"{settings.FOUNDRY_ENDPOINT.rstrip('/')}/openai/deployments/"
        f"{quote(settings.FOUNDRY_EMBEDDINGS_DEPLOYMENT)}/embeddings?api-version={API_VERSION}"
    )
    request = urllib.request.Request(
        url,
        data=json.dumps({"input": texts}).encode(),
        method="POST",
        headers=auth.headers(),
    )
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise EmbeddingUnavailable(f"Foundry rejected the request with HTTP {error.code}") from error
            failure = error
        except (urllib.error.URLError, OSError) as error:
            failure = error
        else:
            try:
                return json.loads(raw)
            except ValueError as error:
                raise EmbeddingUnavailable(f"Foundry did not return JSON: {error}") from error
        if attempt == ATTEMPTS:
            raise EmbeddingUnavailable(f"Foundry did not answer after {ATTEMPTS} attempts: {failure}") from failure
        time.sleep(backoff.with_jitter(wait_time(failure, attempt), MAX_WAIT))


def vectors_of(answer, expected):
    data = answer.get("data") if isinstance(answer, dict) else None
    if not isinstance(data, list) or len(data) != expected:
        raise EmbeddingUnavailable(
            f"Foundry returned {len(data) if isinstance(data, list) else 'no'} embeddings for {expected} inputs"
        )
    try:
        ordered = sorted(data, key=lambda item: item["index"])
        vectors = [[float(value) for value in item["embedding"]] for item in ordered]
    except (KeyError, TypeError, ValueError) as error:
        raise EmbeddingUnavailable(f"Foundry returned a malformed embedding: {error!r}") from error
    if not all(vectors) or len({len(vector) for vector in vectors}) > 1:
        raise EmbeddingUnavailable("Foundry returned empty or uneven embeddings")
    return vectors


def embed_texts(texts):
    if settings.FOUNDRY_ENDPOINT == FAKE:
        return [fake_embedding(text) for text in texts]
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        vectors += vectors_of(post_batch(batch), len(batch))
    return vectors
