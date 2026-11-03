from uuid import uuid4

from django.utils.text import slugify
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..catalog_serializers import ExamCreateSerializer, ProviderCreateSerializer, code_taken_message
from ..inputs import body
from ..store import catalog, files, imports
from .access import check_capacity, is_stalled, job_data, load_job, start_deleting, visible_jobs
from .processing import WAITING, source_name
from .upload_views import create_upload_job, detect_kind

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_GIVEN_AREAS = 60


class ImportList(APIView):
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request):
        return Response([job_data(job) for job in visible_jobs(imports.list_jobs(None if request.user.is_admin else request.user.username))])

    def post(self, request):
        check_capacity(request.user)
        if request.content_type == "application/json":
            return create_upload_job(request)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Attach the file to import."})
        if upload.size > MAX_UPLOAD_BYTES:
            raise ValidationError({"file": f"The file can be at most {MAX_UPLOAD_BYTES // 2**20} MB."})
        data = upload.read()
        job = imports.create_job(imports.ImportJob(id=uuid4().hex[:16], user=request.user.username, kind=detect_kind(data[:16], allow_pdf=False), filename=upload.name[:200], status="uploaded"))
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


def text_of(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ""


def new_provider(new):
    """{provider: slug} for an existing provider, or {provider_name: name} for a proposed one that an admin creates when the exam is added."""
    slug, name = text_of(new.get("provider"), 100), text_of(new.get("provider_name"), 100)
    if slug:
        if catalog.get_provider(slug) is None:
            raise ValidationError({"new_exam.provider": "Choose a provider."})
        return {"provider": slug}
    if not slugify(name):
        raise ValidationError({"new_exam.provider": "Choose a provider, or name a new one."})
    if catalog.get_provider(slugify(name)):
        return {"provider": slugify(name)}
    if catalog.get_provider(slugify(name), include_deleted=True):
        raise ValidationError({"new_exam.provider": "A provider with this name was deleted; an admin can restore it."})
    return {"provider_name": name}


def given_areas(value):
    """The area names an uploader listed for a new exam (blank lines dropped); raises when there are too many, too long or repeated ones."""
    if value in (None, []):
        return []
    names = [text_of(name, 255) for name in value] if isinstance(value, list) else None
    if names is None or len(names) > MAX_GIVEN_AREAS or len({name.lower() for name in names if name}) != len([name for name in names if name]):
        raise ValidationError({"new_exam.areas": f"List up to {MAX_GIVEN_AREAS} different area names."})
    return [name for name in names if name]


def require_areas(job, new_exam):
    """A PDF has no areas of its own, so a new exam for one needs the uploader's list; a JSON file brings its own."""
    if new_exam and job.kind == "pdf" and not new_exam.get("areas_given"):
        raise ValidationError({"new_exam.areas": "List the areas of the new exam, one per line; the questions are sorted into them."})


def exam_details(data):
    """(exam slug, new exam dict) from a start request; exactly one of them."""
    if data.get("exam"):
        exam = catalog.get_exam(data["exam"]) if isinstance(data["exam"], str) else None
        if exam is None:
            raise ValidationError({"exam": "Choose an existing exam."})
        return exam.slug, {}
    new = data.get("new_exam")
    if not isinstance(new, dict) or not text_of(new.get("code"), 120) or not text_of(new.get("title"), 255):
        raise ValidationError({"exam": "Choose an exam, or give the provider, code and title of a new one."})
    taken = catalog.get_exam(slugify(new["code"]), include_deleted=True)
    if taken:
        raise ValidationError({"new_exam.code": code_taken_message(taken) + ("" if taken.deleted_at else " Choose it instead.")})
    details = {**new_provider(new), "code": text_of(new["code"], 120), "title": text_of(new["title"], 255)}
    areas = given_areas(new.get("areas"))
    if areas:
        details["areas_given"] = areas
    if text_of(new.get("official_url"), 500):
        details["official_url"] = text_of(new["official_url"], 500)
    return "", details


class ImportStart(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        exam, new_exam = exam_details(body(request))
        require_areas(job, new_exam)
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


class ImportExam(APIView):
    """An admin changes which exam (or new exam, provider and code) a reviewed import is for."""

    def patch(self, request, job_id):
        if not request.user.is_admin:
            raise PermissionDenied("Only admins can change the exam of an import.")
        job = load_job(request, job_id)
        if job.status not in ("review", "failed"):
            raise ValidationError({"status": "The exam can be changed while an import is in review."})
        exam, new_exam = exam_details(body(request))
        require_areas(job, new_exam)
        if new_exam and job.new_exam.get("areas"):
            new_exam["areas"] = job.new_exam["areas"]
        imports.update_job(job.id, lambda stored: (setattr(stored, "exam", exam), setattr(stored, "new_exam", new_exam)))
        # the closest questions and the areas depend on these, so a change means checking again
        if (exam != job.exam or new_exam.get("areas_given") != job.new_exam.get("areas_given")) and job.status == "review":
            imports.update_job(job.id, lambda stored: (setattr(stored, "status", "processing"), setattr(stored, "stage", WAITING)))
            queue_job(job.id)
        return Response(job_data(imports.get_job(job.id)))


class ImportDetail(APIView):
    def get(self, request, job_id):
        job = load_job(request, job_id)
        return Response({**job_data(job), "counts": imports.summary(job.id) if job.status in ("review", "done", "committing") else job.counts})

    def delete(self, request, job_id):
        job = load_job(request, job_id)
        if job.status in ("processing", "committing") and not is_stalled(job):
            raise ValidationError({"status": "This import is busy; delete it when it has finished."})
        start_deleting(job)
        return Response(status=204)


class ImportCommit(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        if not job.exam and not request.user.is_admin:
            raise PermissionDenied("An admin has to approve a new exam; ask one to open this import.")
        begin(job.id, "review", lambda stored: (setattr(stored, "status", "committing"), setattr(stored, "stage", WAITING), setattr(stored, "committer", request.user.username), setattr(stored, "error", ""), setattr(stored, "done", 0), setattr(stored, "total", 0)))
        try:
            if not job.exam:
                exam = create_exam(job)
                imports.update_job(job.id, lambda stored: setattr(stored, "exam", exam.slug))
            imports.enqueue(job.id, "commit")
        except Exception:
            imports.update_job(job.id, lambda stored: setattr(stored, "status", "review"))
            raise
        return Response(job_data(imports.get_job(job.id)), status=202)


def ensure_provider(new):
    """The slug of the exam's provider; a proposed provider is created now (an admin is committing)."""
    if new.get("provider"):
        return new["provider"]
    if catalog.get_provider(slugify(new["provider_name"])):
        return slugify(new["provider_name"])  # made by an earlier attempt of this commit
    serializer = ProviderCreateSerializer(data={"name": new["provider_name"]})
    serializer.is_valid(raise_exception=True)
    return serializer.save().slug


def create_exam(job):
    new = job.new_exam
    serializer = ExamCreateSerializer(data={"provider": ensure_provider(new), "code": new.get("code"), "title": new.get("title"), "official_url": new.get("official_url", ""), "areas": new.get("areas") or []})
    serializer.is_valid(raise_exception=True)
    return serializer.save()
