"""Where and how a model request is sent: the Azure Foundry shape, or any OpenAI-compatible server."""

from urllib.parse import quote

from django.conf import settings

CHAT_API_VERSION = "2025-04-01-preview"
EMBEDDINGS_API_VERSION = "2024-10-21"


def is_openai():
    return settings.MODEL_PROVIDER == "openai"


def base():
    return settings.FOUNDRY_ENDPOINT.rstrip("/")


def chat_url(deployment):
    if is_openai():
        return f"{base()}/chat/completions"
    return f"{base()}/openai/deployments/{quote(deployment)}/chat/completions?api-version={CHAT_API_VERSION}"


def embeddings_url(deployment):
    if is_openai():
        return f"{base()}/embeddings"
    return f"{base()}/openai/deployments/{quote(deployment)}/embeddings?api-version={EMBEDDINGS_API_VERSION}"


def chat_body(body, model):
    """Foundry takes the model from the URL; OpenAI-style servers want it in the body, a `system` role and no reasoning effort."""
    if not is_openai():
        return body
    messages = [
        {**message, "role": "system"} if message["role"] == "developer" else message for message in body["messages"]
    ]
    return {
        **{key: value for key, value in body.items() if key != "reasoning_effort"},
        "messages": messages,
        "model": model,
    }


def embeddings_body(body, model):
    return {**body, "model": model} if is_openai() else body
