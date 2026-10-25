from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .flags import open_groups as open_flag_groups
from .inputs import parse_int
from .pagination import paginate
from .permissions import Permissions
from .problems import PROBLEM_LABELS, accepted_ids, has_open_problem, problem_rows, problems_of, question_row
from .question_validation import validate_submission
from .retirement import MAX_REASON, set_retired
from .serializers import NO_AREA, NO_CONTEXT, question_data
from .store import catalog, questions
from .store.records import PANEL_KINDS, QUESTION_TYPES, STATUS_UNVERIFIED, STATUS_VERIFIED, now_iso
from .submissions import create_submission, update_submission, verify_question
from .views import load_exam


def area_filter(areas):
    unknown = [area for area in areas if area != NO_AREA and parse_int(area) is None]
    if unknown:
        raise ValidationError({"area": f"Unknown area {unknown}; expected area ids or {NO_AREA!r}"})
    wanted = {parse_int(area) for area in areas if area != NO_AREA} | ({0} if NO_AREA in areas else set())
    return lambda row: row["area_id"] in wanted


def context_filter(contexts):
    allowed = [*PANEL_KINDS, NO_CONTEXT]
    unknown = [context for context in contexts if context not in allowed]
    if unknown:
        raise ValidationError({"context": f"Unknown context {unknown}; expected any of {allowed}"})
    wanted = {"" if context == NO_CONTEXT else context for context in contexts}
    return lambda row: row["panel_kind"] in wanted


def type_filter(types):
    unknown = [question_type for question_type in types if question_type not in QUESTION_TYPES]
    if unknown:
        raise ValidationError({"type": f"Unknown type {unknown}; expected any of {QUESTION_TYPES}"})
    return lambda row: row["type"] in types


def retired_mode(request):
    mode = request.query_params.get("retired", "hide")
    if mode not in questions.RETIRED_MODES:
        raise ValidationError({"retired": f"Choose one of {list(questions.RETIRED_MODES)}."})
    return mode


def filtered(request, rows):
    if request.query_params.get("verified_only") == "1":
        rows = [row for row in rows if row["status"] == STATUS_VERIFIED]
    for name, build in [("area", area_filter), ("context", context_filter), ("type", type_filter)]:
        values = request.query_params.getlist(name)
        if values:
            keep = build(values)
            rows = [row for row in rows if keep(row)]
    return rows


def parse_id(question_id):
    exam_slug, _, text = question_id.rpartition(".")
    number = parse_int(text)
    if not exam_slug or number is None:
        raise NotFound("Question not found.")
    return exam_slug, number


def load_question(question_id):
    exam_slug, number = parse_id(question_id)
    question = questions.get_question(exam_slug, number)
    exam = catalog.get_exam(exam_slug)
    if question is None or exam is None or question.deleted_at:
        raise NotFound("Question not found.")
    return question, exam


def panels_for(listed):
    """{exam slug: {panel id: Panel}} for the panels these questions use (only those are read)."""
    wanted = {}
    for question in listed:
        if question.panel_id:
            wanted.setdefault(question.exam, set()).add(question.panel_id)
    return {slug: catalog.get_panels(slug, ids) for slug, ids in wanted.items()}


def panels_of(exam_slug, listed):
    return panels_for(listed).get(exam_slug, {})


class ExamQuestionList(APIView):
    def get(self, request, slug):
        exam = load_exam(slug)
        envelope, page_rows = paginate(request, filtered(request, questions.scan(slug, retired=retired_mode(request))))
        full = questions.fetch((slug, row["number"]) for row in page_rows)
        panels, permissions = panels_of(slug, full.values()), Permissions(request.user)
        return Response({**envelope, "results": [question_data(full[(slug, row["number"])], exam, panels, permissions) for row in page_rows if (slug, row["number"]) in full]})

    def post(self, request, slug):
        exam = load_exam(slug)
        cleaned = validate_submission(exam, catalog.list_panel_summaries(slug), request.data)
        question = create_submission(exam, cleaned, request.user)
        return Response(question_data(question, exam, panels_of(slug, [question]), Permissions(request.user)), status=201)


class QuestionDetail(APIView):
    def get(self, request, pk):
        question, exam = load_question(pk)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), Permissions(request.user)))

    def patch(self, request, pk):
        question, exam = load_question(pk)
        permissions = Permissions(request.user)
        if not permissions.can_edit_question(question):
            raise PermissionDenied("You can edit your own unverified questions, or any question of an exam you maintain.")
        cleaned = validate_submission(exam, catalog.list_panel_summaries(exam.slug), request.data)
        update_submission(question, exam, cleaned, request.user)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), permissions))

    def delete(self, request, pk):
        question, exam = load_question(pk)
        if not Permissions(request.user).can_maintain(exam.slug):
            raise PermissionDenied("Only maintainers of this exam can delete questions.")
        question.deleted_at, question.deleted_by = now_iso(), request.user.username
        questions.save_question(question)
        catalog.recount(exam.slug)
        return Response(status=204)


class QuestionVerify(APIView):
    def post(self, request, pk):
        question, exam = load_question(pk)
        permissions = Permissions(request.user)
        if not permissions.can_maintain(exam.slug):
            raise PermissionDenied("Only maintainers of this exam can verify questions.")
        verify_question(question, request.user)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), permissions))


class QuestionAccept(APIView):
    """Maintainers accept (or reopen) a problem of a question, e.g. a reveal-only answer that stays as it is; its review status and the exam's PDFs are untouched."""

    def post(self, request, pk):
        question, exam = load_question(pk)
        permissions = Permissions(request.user)
        if not permissions.can_maintain(exam.slug):
            raise PermissionDenied("Only maintainers of this exam can accept problems.")
        data = request.data if isinstance(request.data, dict) else {}
        problem, accepted = data.get("problem"), data.get("accepted")
        present = {item["id"] for item in problems_of(question_row(question))}
        if not isinstance(problem, str) or problem not in present:
            raise ValidationError({"problem": f"This question has no such problem; it has {sorted(present) or 'none'}."})
        if type(accepted) is not bool:
            raise ValidationError({"accepted": "Must be true or false."})
        ids = accepted_ids(question.accepted)
        ids = ids | {problem} if accepted else ids - {problem}
        question.accepted = ",".join(sorted(ids))
        questions.save_question(question)
        return Response({**question_data(question, exam, panels_of(exam.slug, [question]), permissions), "problems": problems_of(question_row(question))})


class QuestionRetire(APIView):
    """Maintainers retire a question (it becomes inactive, nothing is deleted) or bring it back."""

    def post(self, request, pk):
        question, exam = load_question(pk)
        if not Permissions(request.user).can_maintain(exam.slug):
            raise PermissionDenied("Only maintainers of this exam can retire questions.")
        data = request.data if isinstance(request.data, dict) else {}
        retired, reason = data.get("retired"), data.get("reason", "")
        if type(retired) is not bool:
            raise ValidationError({"retired": "Must be true or false."})
        if not isinstance(reason, str) or len(reason) > MAX_REASON:
            raise ValidationError({"reason": f"Send text of at most {MAX_REASON} characters."})
        set_retired(question, request.user, retired, reason)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), Permissions(request.user)))


REVIEW_KINDS = ("unverified", "problems", "flags", "retired")


class ReviewList(APIView):
    """Questions that need work in the exams the user maintains: `kind=unverified` (oldest first) or `kind=problems` (such as no area)."""

    def get(self, request):
        permissions = Permissions(request.user)
        if not permissions.is_admin and not permissions.maintained_slugs:
            raise PermissionDenied("Only maintainers can review questions.")
        kind = request.query_params.get("kind", "unverified")
        if kind not in REVIEW_KINDS:
            raise ValidationError({"kind": f"Choose one of {list(REVIEW_KINDS)}."})
        problem = request.query_params.get("problem", "")
        if problem and problem not in PROBLEM_LABELS:
            raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
        exams = {exam.slug: exam for exam in permissions.maintained_exams()}
        found = {
            "unverified": [row for slug, exam in exams.items() if exam.counts[STATUS_UNVERIFIED] for row in questions.scan(slug, "status eq @status", {"status": STATUS_UNVERIFIED})],
            "problems": [row for row in problem_rows(exams) if has_open_problem(row)],
            "flags": [],  # listed by /api/review/flags/; here only counted
            "retired": [row for slug, exam in exams.items() if exam.counts.get("retired") for row in questions.scan(slug, retired="only")],
        }
        open_problems = {}
        for row in found["problems"]:
            for item in problems_of(row):
                open_problems[item["id"]] = open_problems.get(item["id"], 0) + (not item["accepted"])
        rows = found[kind]
        if kind == "problems" and problem:
            rows = [row for row in rows if any(item["id"] == problem and not item["accepted"] for item in problems_of(row))]
        counts = {}
        for row in rows:
            counts[row["exam"]] = counts.get(row["exam"], 0) + 1
        wanted = request.query_params.get("exam")
        order = (lambda row: (row["created_at"], row["exam"], row["number"])) if kind == "unverified" else (lambda row: (exams[row["exam"]].code, row["number"]))
        shown = sorted((row for row in rows if not wanted or row["exam"] == wanted), key=order)
        envelope, page_rows = paginate(request, shown)
        full = questions.fetch((row["exam"], row["number"]) for row in page_rows)
        panels = panels_for(full.values())
        results = []
        for row in page_rows:
            if (row["exam"], row["number"]) not in full:
                continue
            question, exam = full[(row["exam"], row["number"])], exams[row["exam"]]
            results.append({**question_data(question, exam, panels.get(exam.slug, {}), permissions), "exam_slug": exam.slug, "exam_code": exam.code, "provider_slug": exam.provider, "problems": problems_of(row)})
        return Response({
            **envelope, "results": results, "kind": kind, "kinds": {**{name: len(items) for name, items in found.items()}, "flags": len(open_flag_groups(exams))}, "problem_kinds": open_problems,
            "exams": [{"slug": slug, "code": exams[slug].code, "count": counts[slug], "areas": [{"id": area["id"], "name": area["name"]} for area in exams[slug].areas]} for slug in sorted(counts, key=lambda slug: exams[slug].code)],
        })
