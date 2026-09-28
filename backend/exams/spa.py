from django.conf import settings
from django.http import FileResponse, Http404


def spa_index(request):
    """Client-side routes (e.g. /microsoft/az-104) all load the built frontend."""
    index = settings.FRONTEND_DIST and settings.FRONTEND_DIST / "index.html"
    if not index or not index.exists():
        raise Http404
    return FileResponse(index.open("rb"), content_type="text/html")
