import msal
from django.conf import settings


def build_client():
    return msal.ConfidentialClientApplication(
        settings.ENTRA_CLIENT_ID,
        client_credential=settings.ENTRA_CLIENT_SECRET,
        authority=f"https://login.microsoftonline.com/{settings.ENTRA_TENANT_ID}",
    )


def email_of(claims):
    return (claims.get("email") or claims.get("preferred_username") or "").lower()
