from uuid import uuid4

from django.utils.text import slugify
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..catalog_serializers import ExamCreateSerializer
from ..inputs import body
from ..store import catalog, files, imports
from . import commit as committing
from .access import check_capacity, is_stalled, job_data, load_job
from .processing import WAITING, source_name
from .upload_views import create_pdf_job

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
NEW_EXAM_KEYS = ("provider", "code", "title", "level", "official_url")


def detect_kind(head):
    head = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    if head[:2] == b"PK":
        return "zip"
    if head[:1] == b"{":
        return "json"
    if head[:5] == b"%PDF-":
        raise ValidationError({"file": "Large PDFs are sent in pieces; use the Import page."})
    raise ValidationError({"file": "Upload a JSON file or a ZIP with a JSON file and an images folder."})


class ImportList(APIView):
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request):
        return Response([job_data(job) for job in imports.list_jobs(None if request.user.is_admin else request.user.username)])

    def post(self, request):
        check_capacity(request.user)
        if request.content_type == "application/json":
            return create_pdf_job(request)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Attach the file to import."})
        if upload.size > MAX_UPLOAD_BYTES:
            raise ValidationError({"file": f"The file can be at most {MAX_UPLOAD_BYTES // 2**20} MB."})
        data = upload.read()
        job = imports.create_job(imports.ImportJob(id=uuid4().hex[:16], user=request.user.username, kind=detect_kind(data[:16]), filename=upload.name[:200], status="uploaded"))
        files.put("imports", f"{job.id}/source", data, "application/octet-stream")
        return Response(job_data(job), status=201)


def begin(job_id, expected, change):
    """Move a job out of `expected` status; the check and the write are one ETag-protected update, so a double click cannot run it twice."""
    def guarded(stored):
        if stored.status != expected:
            raise ValidationError({"status": f"This import is not {expected} any more."})
        change(stored)

    imports.update_job(job_id, guarded)


def queue_job(job_id):
    """Queues the job for a worker; when that fails the job is marked failed, not left waiting for a worker that was never told."""
    try:
        imports.enqueue(job_id)
    except Exception:
        imports.update_job(job_id, lambda stored: (setattr(stored, "status", "failed"), setattr(stored, "error", "The import could not be queued; try again.")))
        raise


def exam_details(data):
    """(exam slug, new exam dict) from a start request; exactly one of them."""
    if data.get("exam"):
        exam = catalog.get_exam(data["exam"]) if isinstance(data["exam"], str) else None
        if exam is None:
            raise ValidationError({"exam": "Choose an existing exam."})
        return exam.slug, {}
    new = data.get("new_exam")
    if not isinstance(new, dict) or not all(isinstance(new.get(key), str) and new[key].strip() for key in ("provider", "code", "title")):
        raise ValidationError({"exam": "Choose an exam, or give the provider, code and title of a new one."})
    if catalog.get_provider(new["provider"]) is None:
        raise ValidationError({"new_exam.provider": "Choose a provider."})
    if catalog.get_exam(slugify(new["code"]), include_deleted=True):
        raise ValidationError({"new_exam.code": "An exam with this code already exists; choose it instead."})
    return "", {key: new[key].strip() for key in NEW_EXAM_KEYS if isinstance(new.get(key), str)}


class ImportStart(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        exam, new_exam = exam_details(body(request))
        begin(job.id, "uploaded", lambda stored: (setattr(stored, "exam", exam), setattr(stored, "new_exam", new_exam), setattr(stored, "status", "processing"), setattr(stored, "stage", WAITING)))
        queue_job(job.id)
        return Response(job_data(imports.get_job(job.id)), status=202)


class ImportRetry(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        if job.status != "failed" and not (job.status == "processing" and is_stalled(job)):
            raise ValidationError({"status": "Only a failed import can be tried again."})
        if files.size_of("imports", source_name(job.id)) is None or not (job.exam or job.new_exam):
            raise ValidationError({"status": "The file or the exam is missing; delete this import and upload it again."})
        imports.update_job(job.id, lambda stored: (setattr(stored, "status", "processing"), setattr(stored, "stage", WAITING), setattr(stored, "error", "")))
        queue_job(job.id)
        return Response(job_data(imports.get_job(job.id)), status=202)


class ImportDetail(APIView):
    def get(self, request, job_id):
        job = load_job(request, job_id)
        return Response({**job_data(job), "counts": imports.summary(job.id) if job.status in ("review", "done", "committing") else job.counts})

    def delete(self, request, job_id):
        job = load_job(request, job_id)
        if job.status in ("processing", "committing") and not is_stalled(job):
            raise ValidationError({"status": "This import is busy; delete it when it has finished."})
        imports.delete_job(job.id)
        files.delete_prefix("imports", f"{job.id}/")
        return Response(status=204)


class ImportCommit(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        if not job.exam and not request.user.is_admin:
            raise PermissionDenied("An admin has to approve a new exam; ask one to open this import.")
        begin(job.id, "review", lambda stored: setattr(stored, "status", "committing"))
        try:
            if not job.exam:
                exam = create_exam(job)
                imports.update_job(job.id, lambda stored: setattr(stored, "exam", exam.slug))
            numbers = committing.commit(job.id, request.user)
        except Exception:
            imports.update_job(job.id, lambda stored: setattr(stored, "status", "review"))
            raise
        return Response({"added": numbers, "job": job_data(imports.get_job(job.id))})


def create_exam(job):
    new = job.new_exam
    serializer = ExamCreateSerializer(data={"provider": new.get("provider"), "code": new.get("code"), "title": new.get("title"), "official_url": new.get("official_url", ""), "areas": new.get("areas") or []})
    serializer.is_valid(raise_exception=True)
    return serializer.save()
