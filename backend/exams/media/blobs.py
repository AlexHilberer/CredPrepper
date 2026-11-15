import re

from django.http import Http404, StreamingHttpResponse

from exams.accounts.identity import login_required
from exams.accounts.permissions import Permissions
from exams.exports import variants as exports
from exams.store import catalog, files, imports
from exams.store import exports as export_store
from exams.store.import_files import page_blob


def is_safe_path(path):
    segments = path.split("/")
    return all(segment not in ("", "..") for segment in segments) and not any(
        char == "\\" or ord(char) < 32 or ord(char) == 127 for char in path
    )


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


def may_read_upload(user, path):
    """Source page renders and crop records are for maintainers only (of that exam for pages)."""
    permissions = Permissions(user)
    segments = path.split("/")
    if segments[0] == "sources":
        return len(segments) > 1 and permissions.can_maintain(segments[1])
    if path.endswith(".crop.json"):
        return permissions.is_admin or bool(permissions.maintained_slugs)
    return True


@login_required
def serve_upload(request, path):
    if not may_read_upload(request.user, path):
        raise Http404
    return stream("uploads", path)


@login_required
def serve_import_page(request, job_id, number):
    """The render of one page of an uploaded PDF, for the import's owner or an admin (shown next to the
    question read from it).
    """
    job = imports.get_job(job_id)
    if job is None or not (request.user.is_admin or job.user == request.user.username):
        raise Http404
    return stream("imports", page_blob(job_id, int(number), "jpg"))


@login_required
def serve_import_image(request, job_id, name):
    """A staged image of an import, for its owner or an admin."""
    job = imports.get_job(job_id)
    if job is None or not (request.user.is_admin or job.user == request.user.username):
        raise Http404
    return stream("imports", f"{job_id}/images/{name}")
