"""Entry point for uvicorn: `uvicorn mcp_server.asgi:application`."""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from mcp_server.app import build_app

application = build_app()
