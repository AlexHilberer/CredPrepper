from random import Random

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.ai.similarity_text import clean, similarity_parts
from exams.catalog.lookups import load_exam
from exams.catalog.serializers import NO_AREA, NO_CONTEXT
from exams.core.inputs import body, parse_int
from exams.core.pagination import paginate
from exams.questions import source_pages
from exams.questions.lookups import load_question, panels_of
from exams.questions.problems import accepted_ids, problems_of, question_row
from exams.questions.question_validation import validate_submission
from exams.questions.retirement import MAX_REASON, set_retired
from exams.questions.serializers import question_data
from exams.questions.submissions import create_submission, update_submission, verify_question
from exams.questions.verification import restore_previous
from exams.store import lifecycle, questions
from exams.store import panels as panel_store
from exams.store.records import PANEL_KINDS, QUESTION_TYPES, STATUS_VERIFIED, now_iso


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


MAX_SEARCH_CHARS = 200


def text_filter(request, slug, rows):
    """`?q=` keeps the questions whose number is the query (`123`, `#123`) or whose text (stem,
    answers; not the explanation) contains every word of it; this reads the documents.
    """
    text = request.query_params.get("q", "").strip()[:MAX_SEARCH_CHARS]
    words = clean(text).split()
    if not words:
        return rows
    digits = text.lstrip("#")
    number = int(digits) if digits.isascii() and digits.isdigit() else None
    kept = []
    for start in range(0, len(rows), questions.FETCH_SIZE):
        chunk = rows[start : start + questions.FETCH_SIZE]
        found = questions.fetch((slug, row["number"]) for row in chunk)
        for row in chunk:
            question = found.get((slug, row["number"]))
            if question is None:
                continue
            haystack = clean(
                " ".join(
                    [question.stem, *similarity_parts(question.type, "", question.answer_text, question.payload)[1:]]
                )
            )
            if row["number"] == number or all(word in haystack for word in words):
                kept.append(row)
    return kept


def seeded_order(request, rows):
    """`?seed=<n>` puts the questions in a random order that stays the same for that seed, so paging works."""
    seed = request.query_params.get("seed")
    if seed is None:
        return rows
    if not seed.isdigit() or len(seed) > 12:
        raise ValidationError({"seed": "Send a whole number."})
    rows = list(rows)
    Random(int(seed)).shuffle(rows)
    return rows


class ExamQuestionList(APIView):
    def get(self, request, slug):
        exam = load_exam(slug)
        envelope, page_rows = paginate(
            request,
            seeded_order(
                request,
                text_filter(request, slug, filtered(request, questions.scan(slug, retired=retired_mode(request)))),
            ),
        )
        full = questions.fetch((slug, row["number"]) for row in page_rows)
        panels, permissions = panels_of(slug, full.values()), Permissions(request.user)
        return Response(
            {
                **envelope,
                "results": [
                    question_data(full[(slug, row["number"])], exam, panels, permissions)
                    for row in page_rows
                    if (slug, row["number"]) in full
                ],
            }
        )

    def post(self, request, slug):
        exam = load_exam(slug)
        cleaned = validate_submission(exam, panel_store.list_panel_summaries(slug), request.data)
        question = create_submission(exam, cleaned, request.user)
        return Response(
            question_data(question, exam, panels_of(slug, [question]), Permissions(request.user)), status=201
        )


class QuestionDetail(APIView):
    def get(self, request, pk):
        question, exam = load_question(pk)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), Permissions(request.user)))

    def patch(self, request, pk):
        question, exam = load_question(pk, request)
        permissions = Permissions(request.user)
        if not permissions.can_edit_question(question):
            raise PermissionDenied(
                "You can edit your own unverified questions, or any question of an exam you maintain."
            )
        cleaned = validate_submission(exam, panel_store.list_panel_summaries(exam.slug), request.data)
        update_submission(question, exam, cleaned, request.user)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), permissions))

    def delete(self, request, pk):
        question, exam = load_question(pk, request)
        require_maintainer(Permissions(request.user), exam.slug, "Only maintainers of this exam can delete questions.")
        question.deleted_at, question.deleted_by = now_iso(), request.user.username
        source_pages.release(question)
        questions.save_question(question)
        lifecycle.recount(exam.slug)
        return Response(status=204)


class QuestionVerify(APIView):
    def post(self, request, pk):
        question, exam = load_question(pk, request)
        permissions = Permissions(request.user)
        require_maintainer(permissions, exam.slug, "Only maintainers of this exam can verify questions.")
        verify_question(question, request.user)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), permissions))


class QuestionRestore(APIView):
    """Maintainers put back the version a question had before the verifier changed it."""

    def post(self, request, pk):
        question, exam = load_question(pk, request)
        permissions = Permissions(request.user)
        require_maintainer(permissions, exam.slug, "Only maintainers of this exam can restore questions.")
        if not question.previous:
            raise ValidationError({"previous": "This question has no earlier version to restore."})
        if question.updated_by != "verifier":
            raise ValidationError(
                {"previous": "Someone edited this question after the verifier, so it cannot be restored."}
            )
        restore_previous(question)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), permissions))


class QuestionAccept(APIView):
    """Maintainers accept (or reopen) a problem, e.g. a reveal-only answer that stays as it is, without
    touching review status or PDFs.
    """

    def post(self, request, pk):
        question, exam = load_question(pk, request)
        permissions = Permissions(request.user)
        require_maintainer(permissions, exam.slug, "Only maintainers of this exam can accept problems.")
        data = body(request)
        problem, accepted = data.get("problem"), data.get("accepted")
        present = {item["id"] for item in problems_of(question_row(question))}
        if not isinstance(problem, str) or problem not in present:
            raise ValidationError(
                {"problem": f"This question has no such problem; it has {sorted(present) or 'none'}."}
            )
        if type(accepted) is not bool:
            raise ValidationError({"accepted": "Must be true or false."})
        ids = accepted_ids(question.accepted)
        ids = ids | {problem} if accepted else ids - {problem}
        question.accepted = ",".join(sorted(ids))
        questions.save_question(question)
        return Response(
            {
                **question_data(question, exam, panels_of(exam.slug, [question]), permissions),
                "problems": problems_of(question_row(question)),
            }
        )


class QuestionRetire(APIView):
    def post(self, request, pk):
        question, exam = load_question(pk, request)
        require_maintainer(Permissions(request.user), exam.slug, "Only maintainers of this exam can retire questions.")
        data = body(request)
        retired, reason = data.get("retired"), data.get("reason", "")
        if type(retired) is not bool:
            raise ValidationError({"retired": "Must be true or false."})
        if not isinstance(reason, str) or len(reason) > MAX_REASON:
            raise ValidationError({"reason": f"Send text of at most {MAX_REASON} characters."})
        set_retired(question, request.user, retired, reason)
        return Response(question_data(question, exam, panels_of(exam.slug, [question]), Permissions(request.user)))
