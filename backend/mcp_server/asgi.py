"""Entry point for uvicorn: `uvicorn mcp_server.asgi:application`."""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from .app import build_app  # noqa: E402  (the app needs Django's settings first)

application = build_app()
