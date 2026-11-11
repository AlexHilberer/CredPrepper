"""Request headers for the Foundry model deployments: an API key, or an Entra token of the running identity."""

from functools import lru_cache

from django.conf import settings

SCOPE = "https://cognitiveservices.azure.com/.default"


@lru_cache(maxsize=1)
def credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential(managed_identity_client_id=settings.AZURE_CLIENT_ID or None)


def headers():
    if settings.FOUNDRY_AUTH == "entra":
        return {"Authorization": f"Bearer {credential().get_token(SCOPE).token}", "Content-Type": "application/json"}
    return {"api-key": settings.FOUNDRY_API_KEY, "Content-Type": "application/json"}


def is_configured():
    """True when a key is set or the Entra identity is used."""
    return settings.FOUNDRY_AUTH == "entra" or bool(settings.FOUNDRY_API_KEY)
