from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.catalog.lookups import load_exam
from exams.core.inputs import body, whole_number
from exams.practice import study
from exams.practice.service import is_tracking
from exams.practice.study_recording import checked_results, known_numbers, mode_of, record_results
from exams.store import study as study_store


class StudyView(APIView):
    def get(self, request, slug):
        load_exam(slug)
        tracking = {mode: is_tracking(request.user, mode) for mode in study.MODES}
        return Response({"tracking": tracking, **study.payload(study_store.get_study(request.user.id, slug))})

    def delete(self, request, slug):
        load_exam(slug)
        mode = mode_of(request.query_params.get("mode"), required=False)
        study_store.modify_study(request.user.id, slug, lambda saved: study.delete_results(saved, mode=mode))
        return Response(status=204)


class StudyQuestionView(APIView):
    def delete(self, request, slug, number):
        load_exam(slug)
        mode = mode_of(request.query_params.get("mode"), required=False)
        study_store.modify_study(request.user.id, slug, lambda saved: study.delete_results(saved, number, mode))
        return Response(status=204)


class StudyResultsView(APIView):
    def post(self, request, slug):
        load_exam(slug)
        data = body(request)
        record_results(request.user, slug, mode_of(data.get("mode")), checked_results(slug, data))
        return Response(status=204)


class StudyTagsView(APIView):
    def put(self, request, slug):
        load_exam(slug)
        data = body(request)
        number = whole_number(data, "number", 1)
        tags = data.get("tags", [])
        marked = data.get("marked")
        if not isinstance(tags, list) or (marked is not None and not isinstance(marked, bool)):
            raise ValidationError({"tags": "Send a list of tag names and true or false for marked."})
        if not known_numbers(slug, [number]):
            raise NotFound("No such question.")
        study_store.modify_study(request.user.id, slug, lambda saved: study.set_tags(saved, number, tags, marked))
        return Response(study.payload(study_store.get_study(request.user.id, slug)))

    def delete(self, request, slug):
        load_exam(slug)
        name = request.query_params.get("name", "")
        study_store.modify_study(request.user.id, slug, lambda saved: study.delete_tag(saved, name))
        return Response(status=204)


class TagRenameView(APIView):
    def post(self, request, slug):
        load_exam(slug)
        data = body(request)
        study_store.modify_study(
            request.user.id, slug, lambda saved: study.rename_tag(saved, data.get("from", ""), data.get("to", ""))
        )
        return Response(study.payload(study_store.get_study(request.user.id, slug)))
