from django.http import Http404, StreamingHttpResponse

from .accounts import login_required
from .store import files


def stream(container_key, path):
    opened = files.open_stream(container_key, path)
    if opened is None:
        raise Http404
    chunks, content_type, size = opened
    response = StreamingHttpResponse(chunks, content_type=content_type or "application/octet-stream")
    response["Content-Length"] = size
    response["Cache-Control"] = "private, max-age=86400"
    return response


@login_required
def serve_media(request, path):
    return stream("media", path)


@login_required
def serve_upload(request, path):
    return stream("uploads", path)
