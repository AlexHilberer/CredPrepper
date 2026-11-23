from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.catalog.lookups import load_exam
from exams.catalog.serializers import area_list
from exams.core.errors import QuestionChanged
from exams.core.inputs import body, is_whole
from exams.core.tally import count_by, has_duplicates
from exams.store import catalog, lifecycle, questions

MAX_NAME = 255


def clean_areas(request, exam):
    """The exam's new area list, in order: known ids are kept, new entries get fresh ids."""
    items = body(request).get("areas")
    if not isinstance(items, list) or not items:
        raise ValidationError({"areas": "Send a list with at least one area."})
    known = {area["id"] for area in exam.areas}
    names, ids, errors = [], [], []
    for position, item in enumerate(items):
        name = item.get("name") if isinstance(item, dict) else None
        area_id = item.get("id") if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_NAME:
            errors.append(f"Area {position + 1} needs a name of 1 to {MAX_NAME} characters.")
        elif area_id is not None and (not is_whole(area_id) or area_id not in known or area_id in ids):
            errors.append(f"Area {position + 1} has an unknown or repeated id.")
        names.append(name.strip() if isinstance(name, str) else "")
        ids.append(area_id)
    if not errors and has_duplicates(names):
        errors.append("Area names must be distinct.")
    if errors:
        raise ValidationError({"areas": errors})
    areas = []
    for position, (name, area_id) in enumerate(zip(names, ids)):
        if area_id is None:
            area_id = exam.take_area_id()
        areas.append({"id": area_id, "name": name, "position": position})
    return areas


def area_summary(exam, rows=None):
    """The areas with their live question counts; `rows` are the exam's live light rows if the caller has them."""
    counts = count_by(questions.scan(exam.slug) if rows is None else rows, "area_id")
    return {
        "areas": area_list(exam, counts),
        "without_area": counts.get(0, 0),
    }


def clear_area(slug, number, removed):
    """Moves a question out of a removed area without overwriting a concurrent edit; False if it changed twice."""
    for _ in range(2):
        question = questions.get_question(slug, number)
        if question is None or question.area_id not in removed:
            return True
        question.area_id = 0
        try:
            questions.save_question(question)
            return True
        except QuestionChanged:
            pass
    return False


class ExamAreas(APIView):
    """Maintainers of the exam (and admins) rename, add and reorder its areas; only admins remove one,
    because its questions end up without an area.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        require_maintainer(Permissions(request.user), slug, "Only maintainers of this exam can see its areas.")
        return Response(area_summary(load_exam(slug)))

    def put(self, request, slug):
        require_maintainer(Permissions(request.user), slug, "Only maintainers of this exam can change its areas.")
        exam = load_exam(slug)
        areas = clean_areas(request, exam)
        removed = {area["id"] for area in exam.areas} - {area["id"] for area in areas}
        if removed and not request.user.is_admin:
            raise PermissionDenied("Only admins can remove an area; rename it instead.")
        orphaned = [row["number"] for row in questions.scan(slug, include_deleted=True) if row["area_id"] in removed]
        skipped = [number for number in orphaned if not clear_area(slug, number, removed)]

        def change(stored):
            stored.last_area_id = max(stored.last_area_id, exam.last_area_id)  # ids handed out above
            stored.replace_areas(areas)

        catalog.update_exam(slug, change)
        summary = area_summary(lifecycle.recount(slug))
        return Response({**summary, "skipped": skipped} if skipped else summary)


class AssignArea(APIView):
    """Give one question an area; maintainers of the exam may, and its review status stays as it is."""

    def post(self, request, slug):
        exam = load_exam(slug)
        require_maintainer(
            Permissions(request.user), slug, "Only maintainers of this exam can set the area of a question."
        )
        data = body(request)
        if not is_whole(data.get("number")):
            raise ValidationError({"number": "Send a question number."})
        if not is_whole(data.get("area_id")) or data["area_id"] not in {area["id"] for area in exam.areas}:
            raise ValidationError({"area_id": "Choose one of this exam's areas."})
        question = questions.get_question(slug, data["number"])
        if question is None:
            raise ValidationError({"number": "No such question."})
        question.area_id = data["area_id"]
        questions.save_question(question)
        lifecycle.recount(slug)
        return Response({"number": question.number, "area_id": question.area_id})
