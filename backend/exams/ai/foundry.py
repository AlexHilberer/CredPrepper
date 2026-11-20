import json
import logging
import math
import zlib
from urllib.parse import quote

from django.conf import settings

from exams.ai import auth, retry
from exams.ai.budget import BudgetExhausted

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


class EmbeddingBudgetExhausted(BudgetExhausted, EmbeddingUnavailable):
    """Best-effort callers tolerate it like any unavailable service; an import re-raises it."""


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


def post_batch(texts):
    url = (
        f"{settings.FOUNDRY_ENDPOINT.rstrip('/')}/openai/deployments/"
        f"{quote(settings.FOUNDRY_EMBEDDINGS_DEPLOYMENT)}/embeddings?api-version={API_VERSION}"
    )
    raw = retry.post_json(
        url,
        {"input": texts},
        auth.headers(),
        ATTEMPTS,
        TIMEOUT,
        EmbeddingUnavailable,
        lambda attempt: attempt,
        MAX_WAIT,
        budget_cls=EmbeddingBudgetExhausted,
    )
    try:
        return json.loads(raw)
    except ValueError as error:
        raise EmbeddingUnavailable(f"Foundry did not return JSON: {error}") from error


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
