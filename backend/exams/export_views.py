from rest_framework.exceptions import PermissionDenied, ValidationError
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
        return Response({"variants": [exports.variant_status(exam, variant) for variant in exports.variants_for(exam)]})

    def post(self, request, slug):
        """Admins build or rebuild one of the exam's PDFs, named by its key."""
        if not Permissions(request.user).is_admin:
            raise PermissionDenied("Only admins can build PDFs.")
        exam = load_exam(slug)
        key = request.data.get("key") if isinstance(request.data, dict) else None
        variant = next((variant for variant in exports.variants_for(exam) if exports.key_of(exports.normalize(variant["options"])) == key), None)
        if variant is None:
            raise ValidationError({"key": "Not one of this exam's PDFs."})
        exports.request_export(exam, exports.normalize(variant["options"]), force=True)
        return Response(status_of(exam, key, export_store.get_export(slug, key)), status=202)


class ExamExportRefresh(APIView):
    """Rebuild all standard PDFs of one exam now."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request, slug):
        exam = load_exam(slug)
        for variant in exports.variants_for(exam):
            exports.request_export(exam, exports.normalize(variant["options"]), force=True)
        return Response({"variants": [exports.variant_status(exam, variant) for variant in exports.variants_for(exam)]}, status=202)


class AdminExports(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        records = export_store.all_exports()
        return Response([
            {"slug": exam.slug, "code": exam.code, "title": exam.title, "provider": exam.provider, "version": exam.version,
             "variants": [exports.variant_status(exam, variant, records) for variant in exports.variants_for(exam)]}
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
        records = export_store.all_exports()
        for exam in catalog.list_exams():
            if request.data.get("exam") not in (None, exam.slug):
                continue
            for variant in exports.variants_for(exam):
                options = exports.normalize(variant["options"])
                state = exports.state_of(exam, records.get((exam.slug, exports.key_of(options))))
                if mode == "all" or state in ("missing", "outdated", "failed"):
                    exports.request_export(exam, options, force=True)
                    queued += 1
        return Response({"queued": queued}, status=202)
