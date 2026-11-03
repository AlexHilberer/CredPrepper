"""Large files (PDF dumps) arrive in small pieces through the API, because a request through the Static Web App may last 45 s at most."""
from uuid import uuid4

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from ..inputs import body, is_whole, parse_int
from ..store import files, imports
from .access import job_data, load_job
from .processing import source_name

MAX_PDF_BYTES = 600 * 1024 * 1024
MAX_PIECE_BYTES = 8 * 1024 * 1024
MAX_PIECES = MAX_PDF_BYTES // (1024 * 1024) + 1


def whole(value, field, minimum):
    number = value if is_whole(value) else parse_int(value)
    if number is None or number < minimum:
        raise ValidationError({field: f"Send a whole number of at least {minimum}."})
    return number


def create_pdf_job(request):
    data = body(request)
    name = data.get("filename")
    if not isinstance(name, str) or not name.strip():
        raise ValidationError({"filename": "Give the name of the file."})
    size = whole(data.get("size"), "size", 1)
    if size > MAX_PDF_BYTES:
        raise ValidationError({"size": f"A PDF can be at most {MAX_PDF_BYTES // 2**20} MB."})
    job = imports.create_job(imports.ImportJob(id=uuid4().hex[:16], user=request.user.username, kind="pdf", filename=name.strip()[:200], status="uploading"))
    return Response({**job_data(job), "piece_size": MAX_PIECE_BYTES // 2}, status=201)


class ImportPiece(APIView):
    def put(self, request, job_id, index):
        job = load_job(request, job_id)
        position = whole(index, "piece", 0)
        if job.status != "uploading" or position >= MAX_PIECES:
            raise ValidationError({"piece": "This import is not receiving a file."})
        data = request.body
        if not data or len(data) > MAX_PIECE_BYTES:
            raise ValidationError({"piece": f"A piece holds 1 byte to {MAX_PIECE_BYTES // 2**20} MB."})
        files.stage_block("imports", source_name(job.id), position, data)
        return Response(status=204)


class ImportComplete(APIView):
    def post(self, request, job_id):
        job = load_job(request, job_id)
        pieces = whole(body(request).get("pieces"), "pieces", 1)
        if job.status != "uploading" or pieces > MAX_PIECES:
            raise ValidationError({"pieces": "This import is not receiving a file."})
        name = source_name(job.id)
        try:
            files.commit_blocks("imports", name, pieces, "application/pdf")
        except ValueError as error:
            raise ValidationError({"pieces": str(error)})
        head = files.read_range("imports", name, 0, 8)
        if not head.startswith(b"%PDF-") or files.size_of("imports", name) > MAX_PDF_BYTES:
            files.delete("imports", name)
            raise ValidationError({"file": "This is not a PDF (or it is too large)."})
        imports.update_job(job.id, lambda stored: setattr(stored, "status", "uploaded"))
        return Response(job_data(imports.get_job(job.id)))
