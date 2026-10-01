from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import exports
from .admin_api import IsAppAdmin
from .permissions import Permissions
from .store import catalog, exports as export_store
from .views import load_exam


def status_of(exam, key, record):
    state = exports.state_of(exam, record)
    has_file = bool(record and record.generated_at)
    return {
        "key": key, "state": state, "generated_at": record.generated_at if has_file else None,
        "url": f"/api/exports/{exam.provider}/{exam.slug}/{key}.pdf" if has_file else None, "error": record.error if record else "",
    }


class ExamExports(APIView):
    def get(self, request, slug):
        exam = load_exam(slug)
        return Response({"variants": [exports.variant_status(exam, variant) for variant in exports.STANDARD_VARIANTS], "can_refresh": Permissions(request.user).is_admin})

    def post(self, request, slug):
        exam = load_exam(slug)
        options = exports.normalize(request.data.get("options") if isinstance(request.data, dict) else None, [area["id"] for area in exam.areas])
        key, _ = exports.request_export(exam, options)
        return Response(status_of(exam, key, export_store.get_export(slug, key)), status=202)


class ExportStatus(APIView):
    def get(self, request, slug, key):
        exam = load_exam(slug)
        record = export_store.get_export(slug, key)
        if record is None:
            raise NotFound("Unknown export.")
        return Response(status_of(exam, key, record))


class ExamExportRefresh(APIView):
    """Rebuild all standard PDFs of one exam now."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request, slug):
        exam = load_exam(slug)
        for variant in exports.STANDARD_VARIANTS:
            exports.request_export(exam, exports.normalize(variant["options"]), force=True)
        return Response({"variants": [exports.variant_status(exam, variant) for variant in exports.STANDARD_VARIANTS]}, status=202)


class AdminExports(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        return Response([
            {"slug": exam.slug, "code": exam.code, "title": exam.title, "provider": exam.provider, "version": exam.version,
             "variants": [exports.variant_status(exam, variant) for variant in exports.STANDARD_VARIANTS]}
            for exam in catalog.list_exams()
        ])


class AdminExportsRefresh(APIView):
    """`{"mode": "outdated"}` queues what is missing, outdated or failed; `{"mode": "all"}` rebuilds everything; `exam` limits it to one exam."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request):
        mode = request.data.get("mode", "outdated")
        if mode not in ("outdated", "all"):
            raise PermissionDenied("Mode must be 'outdated' or 'all'.")
        queued = 0
        for exam in catalog.list_exams():
            if request.data.get("exam") not in (None, exam.slug):
                continue
            for variant in exports.STANDARD_VARIANTS:
                options = exports.normalize(variant["options"])
                state = exports.state_of(exam, export_store.get_export(exam.slug, exports.key_of(options)))
                if mode == "all" or state in ("missing", "outdated", "failed"):
                    exports.request_export(exam, options, force=True)
                    queued += 1
        return Response({"queued": queued}, status=202)
