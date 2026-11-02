import re

from django.http import Http404, StreamingHttpResponse

from . import exports
from .accounts import login_required
from .store import catalog, exports as export_store, files, imports


def is_safe_path(path):
    segments = path.split("/")
    return all(segment not in ("", "..") for segment in segments) and not any(char == "\\" or ord(char) < 32 or ord(char) == 127 for char in path)


def stream(container_key, path):
    if not is_safe_path(path):
        raise Http404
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
    response = stream("exports", export_store.pdf_name(provider, exam, key))
    record, exam_record = export_store.get_export(exam, key), catalog.get_exam(exam)
    variant = exports.file_label(record.options) if record else "custom"
    code = re.sub(r"[^A-Za-z0-9-]+", "-", exam_record.code if exam_record else exam)
    day = record.generated_at[:10] if record and record.generated_at else "latest"
    response["Content-Disposition"] = f'attachment; filename="{code}_{variant}_{day}.pdf"'
    return response


@login_required
def serve_upload(request, path):
    return stream("uploads", path)


@login_required
def serve_import_image(request, job_id, name):
    """A staged image of an import, for its owner or an admin."""
    job = imports.get_job(job_id)
    if job is None or not (request.user.is_admin or job.user == request.user.username):
        raise Http404
    return stream("imports", f"{job_id}/images/{name}")
