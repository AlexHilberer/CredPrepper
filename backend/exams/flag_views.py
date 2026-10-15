from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from . import flags
from .permissions import Permissions
from .question_views import load_question, panels_of
from .serializers import question_data
from .store import catalog, questions
from .store import flags as flag_store
from .store.records import now_iso


def flag_data(flag, show_user=False):
    data = {
        "id": flag_store.public_id(flag), "exam": flag.exam, "number": flag.number, "kind": flag.kind, "reason": flag.reason, "link": flag.link,
        "status": flag.status, "note": flag.note, "retired_question": flag.retired_question, "created_at": flag.created_at, "resolved_at": flag.resolved_at or None,
    }
    return {**data, "username": flag.username} if show_user else data


def load_flag(exam_slug, public):
    flag = flag_store.get_flag(exam_slug, public)
    if flag is None:
        raise NotFound("Flag not found.")
    return flag


class QuestionFlags(APIView):
    """Any signed-in user flags a question as retired or as having a wrong answer."""

    def post(self, request, pk):
        question, _ = load_question(pk)
        data = request.data if isinstance(request.data, dict) else {}
        return Response(flag_data(flags.create_flag(question, request.user, data)), status=201)


class MyFlags(APIView):
    """The user's own flags with the maintainers' answers; `?summary=1` returns only the counts for the menu."""

    def get(self, request):
        mine = flag_store.list_for_user(request.user.id, request.query_params.get("exam") or None)
        if request.query_params.get("summary") == "1":
            return Response(summary_of(mine))
        exams = {exam.slug: exam for exam in catalog.list_exams()}
        mine = [flag for flag in mine if flag.exam in exams]
        full = questions.fetch((flag.exam, flag.number) for flag in mine)
        results = []
        for flag in mine:
            question = full.get((flag.exam, flag.number))
            if question is None or question.deleted_at:
                continue
            exam = exams[flag.exam]
            results.append({**flag_data(flag), "seen": bool(flag.seen_at) or flag.status == flag_store.STATUS_OPEN, "exam_code": exam.code, "exam_slug": exam.slug, "provider_slug": exam.provider, "stem": question.stem[:400], "question_retired": question.retired})
        return Response({**summary_of(mine), "results": results})


def summary_of(mine):
    return {"unseen": sum(flag.status != flag_store.STATUS_OPEN and not flag.seen_at for flag in mine), "open": sum(flag.status == flag_store.STATUS_OPEN for flag in mine)}


class FlagsSeen(APIView):
    def post(self, request):
        for flag in flag_store.list_for_user(request.user.id):
            if flag.status != flag_store.STATUS_OPEN and not flag.seen_at:
                flag.seen_at = now_iso()
                flag_store.save_flag(flag)
        return Response(status=204)


class FlagDetail(APIView):
    def delete(self, request, exam_slug, flag_id):
        flag = load_flag(exam_slug, flag_id)
        if flag.user != request.user.id or flag.status != flag_store.STATUS_OPEN:
            raise PermissionDenied("You can only withdraw your own open flags.")
        flag_store.delete_flag(flag)
        return Response(status=204)


class FlagResolve(APIView):
    def post(self, request, exam_slug, flag_id):
        flag = load_flag(exam_slug, flag_id)
        if not Permissions(request.user).can_maintain(exam_slug):
            raise PermissionDenied("Only maintainers of this exam can answer flags.")
        question, exam = load_question(f"{exam_slug}.{flag.number}")
        data = request.data if isinstance(request.data, dict) else {}
        resolved = flags.resolve(flag, question, request.user, data)
        return Response({"flag": flag_data(resolved, show_user=True), "question": question_data(question, exam, panels_of(exam_slug), Permissions(request.user))})


class ReviewFlags(APIView):
    """Open flags of the exams the user maintains, one card per question and kind."""

    def get(self, request):
        permissions = Permissions(request.user)
        if not permissions.is_admin and not permissions.maintained_slugs:
            raise PermissionDenied("Only maintainers can review flags.")
        exams = {exam.slug: exam for exam in permissions.maintained_exams()}
        wanted = request.query_params.get("exam")
        groups = flags.open_groups([slug for slug in sorted(exams, key=lambda slug: exams[slug].code) if not wanted or slug == wanted])
        full = questions.fetch((slug, number) for slug, number, _ in groups)
        panels, results, counts = {}, [], {}
        for (slug, number, kind), items in groups.items():
            question = full.get((slug, number))
            if question is None or question.deleted_at:
                continue
            exam = exams[slug]
            panels.setdefault(slug, panels_of(slug))
            counts[slug] = counts.get(slug, 0) + 1
            results.append({
                "question": question_data(question, exam, panels[slug], permissions), "exam_slug": slug, "exam_code": exam.code, "provider_slug": exam.provider,
                "kind": kind, "flag_id": flag_store.public_id(items[0]), "flags": [flag_data(item, show_user=True) for item in items],
            })
        return Response({"count": len(results), "results": results, "exams": [{"slug": slug, "code": exams[slug].code, "count": counts[slug]} for slug in sorted(counts, key=lambda slug: exams[slug].code)]})
