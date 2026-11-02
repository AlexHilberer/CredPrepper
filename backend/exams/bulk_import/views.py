from uuid import uuid4

from django.utils.text import slugify
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..catalog_serializers import ExamCreateSerializer
from ..inputs import body
from ..store import catalog, files, imports
from . import commit as committing
from .access import job_data, load_job
from .processing import WAITING

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_ACTIVE_JOBS = 2
MAX_STORED_JOBS = 10
NEW_EXAM_KEYS = ("provider", "code", "title", "level", "official_url")


def detect_kind(head):
    head = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    if head[:2] == b"PK":
        return "zip"
    if head[:1] == b"{":
        return "json"
    if head[:5] == b"%PDF-":
        raise ValidationError({"file": "PDF import is not available yet; upload a JSON or ZIP file."})
    raise ValidationError({"file": "Upload a JSON file or a ZIP with a JSON file and an images folder."})


class ImportList(APIView):
    parser_classes = [MultiPartParser]

    def get(self, request):
        return Response([job_data(job) for job in imports.list_jobs(None if request.user.is_admin else request.user.username)])

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Attach the file to import."})
        if upload.size > MAX_UPLOAD_BYTES:
            raise ValidationError({"file": f"The file can be at most {MAX_UPLOAD_BYTES // 2**20} MB."})
        mine = imports.list_jobs(request.user.username)
        if sum(job.status in imports.ACTIVE for job in mine) >= MAX_ACTIVE_JOBS:
            raise ValidationError({"file": f"You can have {MAX_ACTIVE_JOBS} imports running at once; wait for one to finish."})
        if len(mine) >= MAX_STORED_JOBS:
            raise ValidationError({"file": f"You have {MAX_STORED_JOBS} imports stored; delete finished ones first."})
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
        imports.enqueue(job.id)
        return Response(job_data(imports.get_job(job.id)), status=202)


class ImportDetail(APIView):
    def get(self, request, job_id):
        job = load_job(request, job_id)
        return Response({**job_data(job), "counts": imports.summary(job.id) if job.status in ("review", "done", "committing") else job.counts})

    def delete(self, request, job_id):
        job = load_job(request, job_id)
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
