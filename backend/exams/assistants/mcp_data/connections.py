import time

from django.conf import settings
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.store import mcp_vault as vault


def connections_of(user_id):
    """One entry per app the person connected: the refresh token is what keeps a connection alive."""
    rows = vault.rows_of(vault.TOKENS, "user eq @user and kind eq 'refresh'", {"user": user_id})
    newest = {}
    for row in rows:
        if (row.get("expires_at") or 0) > time.time() and row["created_at"] > newest.get(
            row["client_id"], {"created_at": 0}
        )["created_at"]:
            newest[row["client_id"]] = row
    connections = []
    for row in newest.values():
        client = (vault.fetch(vault.CLIENTS, row["client_id"]) or {}).get("client", {})
        connections.append(
            {
                "id": row["client_id"],
                "name": client.get("client_name") or "An assistant",
                "connected_at": row["created_at"],
            }
        )
    return sorted(connections, key=lambda item: -item["connected_at"])


class Assistants(APIView):
    def get(self, request):
        return Response(
            {
                "url": f"{settings.MCP_PUBLIC_URL}/mcp" if settings.MCP_PUBLIC_URL else "",
                "connections": connections_of(request.user.id),
            }
        )


class AssistantDetail(APIView):
    def delete(self, request, client_id):
        rows = vault.rows_of(
            vault.TOKENS, "user eq @user and client eq @client", {"user": request.user.id, "client": client_id}
        )
        if not rows:
            raise NotFound("This assistant is not connected.")
        for row in rows:
            vault.drop(vault.TOKENS, row["row"])
        return Response(status=204)
