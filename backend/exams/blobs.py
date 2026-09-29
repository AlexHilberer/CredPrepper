import re

from django.http import Http404, StreamingHttpResponse

from . import exports
from .accounts import login_required
from .store import catalog, exports as export_store, files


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
def serve_export(request, provider, exam, key):
    response = stream("exports", f"{provider}/{exam}/{key}.pdf")
    record, exam_record = export_store.get_export(exam, key), catalog.get_exam(exam)
    variant = next((item["id"] for item in exports.STANDARD_VARIANTS if exports.key_of(exports.normalize(item["options"])) == key), "custom")
    code = re.sub(r"[^A-Za-z0-9-]+", "-", exam_record.code if exam_record else exam)
    day = record.generated_at[:10] if record and record.generated_at else "latest"
    response["Content-Disposition"] = f'attachment; filename="{code}_{variant}_{day}.pdf"'
    return response


@login_required
def serve_upload(request, path):
    return stream("uploads", path)
