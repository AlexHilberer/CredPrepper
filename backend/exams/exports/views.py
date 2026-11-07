from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import IsAppAdmin, Permissions
from exams.catalog.lookups import load_exam
from exams.core.inputs import body
from exams.exports import variants as exports
from exams.store import catalog
from exams.store import exports as export_store


def status_of(exam, key, record):
    state = exports.state_of(exam, record)
    has_file = bool(record and record.generated_at)
    return {
        "key": key,
        "state": state,
        "generated_at": record.generated_at if has_file else None,
        "url": f"/api/exports/{exam.provider}/{exam.slug}/{key}.pdf" if has_file else None,
        "error": record.error if record else "",
    }


class ExamExports(APIView):
    def get(self, request, slug):
        """The exam's PDFs; with `?unverified=1` the ones that also hold unverified questions (built on request)."""
        exam = load_exam(slug)
        return Response(
            {
                "variants": [
                    exports.variant_status(exam, variant)
                    for variant in exports.variants_for(exam, request.query_params.get("unverified") == "1")
                ]
            }
        )

    def post(self, request, slug):
        """Admins build or rebuild any of the exam's PDFs by key; everyone else may only ask for an unverified one."""
        exam = load_exam(slug)
        is_admin = Permissions(request.user).is_admin
        key = request.data.get("key") if isinstance(request.data, dict) else None
        allowed = [*exports.variants_for(exam, True), *(exports.variants_for(exam) if is_admin else [])]
        variant = next(
            (variant for variant in allowed if exports.key_of(exports.normalize(variant["options"])) == key), None
        )
        if variant is None:
            if (
                not is_admin
                and isinstance(key, str)
                and any(
                    exports.key_of(exports.normalize(item["options"])) == key for item in exports.variants_for(exam)
                )
            ):
                raise PermissionDenied("Only admins can build the ready-made PDFs.")
            raise ValidationError({"key": "Not one of this exam's PDFs."})
        exports.request_export(exam, exports.normalize(variant["options"]), force=is_admin)
        return Response(status_of(exam, key, export_store.get_export(slug, key)), status=202)


class ExamExportRefresh(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request, slug):
        exam = load_exam(slug)
        for variant in exports.variants_for(exam):
            exports.request_export(exam, exports.normalize(variant["options"]), force=True)
        return Response(
            {"variants": [exports.variant_status(exam, variant) for variant in exports.variants_for(exam)]}, status=202
        )


class AdminExports(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        records = export_store.all_exports()
        return Response(
            [
                {
                    "slug": exam.slug,
                    "code": exam.code,
                    "title": exam.title,
                    "provider": exam.provider,
                    "version": exam.version,
                    "variants": [
                        exports.variant_status(exam, variant, records) for variant in exports.variants_for(exam)
                    ],
                }
                for exam in catalog.list_exams()
            ]
        )


class AdminExportsRefresh(APIView):
    """`{"mode": "outdated"}` queues what is missing, outdated or failed; `{"mode": "all"}` rebuilds
    everything; `exam` limits it to one exam.
    """

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request):
        data = body(request)
        mode = data.get("mode", "outdated")
        if mode not in ("outdated", "all"):
            raise ValidationError({"mode": "Mode must be 'outdated' or 'all'."})
        queued = 0
        records = export_store.all_exports()
        for exam in catalog.list_exams():
            if data.get("exam") not in (None, exam.slug):
                continue
            for variant in exports.variants_for(exam):
                options = exports.normalize(variant["options"])
                state = exports.state_of(exam, records.get((exam.slug, exports.key_of(options))))
                if mode == "all" or state in ("missing", "outdated", "failed"):
                    exports.request_export(exam, options, force=True)
                    queued += 1
        return Response({"queued": queued}, status=202)
