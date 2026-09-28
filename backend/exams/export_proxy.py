from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings
from django.http import Http404, HttpResponse, StreamingHttpResponse

CHUNK_SIZE = 64 * 1024
EXPORT_TIMEOUT_SECONDS = 600
FORWARDED_HEADERS = ["Content-Type", "Content-Disposition", "Content-Length"]


def forward(response):
    return [(name, response.headers[name]) for name in FORWARDED_HEADERS if name in response.headers]


def export_proxy(request, path):
    """Hands /export/... to the exporter service with the user's own cookie; it asks this site for the data."""
    if not settings.EXPORTER_URL:
        raise Http404
    if not request.user.is_authenticated:
        return HttpResponse('{"detail": "Sign in to export."}', status=403, content_type="application/json")
    query = request.META.get("QUERY_STRING", "")
    upstream = Request(f"{settings.EXPORTER_URL}/export/{path}{'?' + query if query else ''}", headers={"Cookie": request.headers.get("Cookie", "")})
    try:
        response = urlopen(upstream, timeout=EXPORT_TIMEOUT_SECONDS)
        status = response.status
    except HTTPError as error:
        response, status = error, error.code
    streamed = StreamingHttpResponse(iter(lambda: response.read(CHUNK_SIZE), b""), status=status)
    for name, value in forward(response):
        streamed[name] = value
    return streamed
