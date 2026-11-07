from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.catalog.serializers import count_by, exam_filter_list
from exams.core.inputs import body
from exams.questions import flags
from exams.questions.lookups import load_question, panels_for, panels_of
from exams.questions.serializers import question_data
from exams.store import catalog, questions
from exams.store import flags as flag_store
from exams.store.records import now_iso


def flag_data(flag, show_user=False):
    data = {
        "id": flag_store.public_id(flag),
        "exam": flag.exam,
        "number": flag.number,
        "kind": flag.kind,
        "reason": flag.reason,
        "link": flag.link,
        "status": flag.status,
        "note": flag.note,
        "retired_question": flag.retired_question,
        "created_at": flag.created_at,
        "resolved_at": flag.resolved_at or None,
    }
    return {**data, "username": flag.username} if show_user else data


def load_flag(exam_slug, public):
    flag = flag_store.get_flag(exam_slug, public)
    if flag is None:
        raise NotFound("Flag not found.")
    return flag


class QuestionFlags(APIView):
    def post(self, request, pk):
        question, _ = load_question(pk)
        data = body(request)
        return Response(flag_data(flags.create_flag(question, request.user, data)), status=201)


class MyFlags(APIView):
    """The user's own flags with the maintainers' answers; `?summary=1` returns only the counts for the menu."""

    def get(self, request):
        exams = {exam.slug: exam for exam in catalog.list_exams()}
        mine = flags.live(flag_store.list_for_user(request.user.id, request.query_params.get("exam") or None), exams)
        if request.query_params.get("summary") == "1":
            return Response(summary_of(mine))
        full = questions.fetch((flag.exam, flag.number) for flag in mine)
        results = []
        for flag in mine:
            question = full.get((flag.exam, flag.number))
            if question is None:
                continue
            exam = exams[flag.exam]
            results.append(
                {
                    **flag_data(flag),
                    "seen": bool(flag.seen_at) or flag.status == flag_store.STATUS_OPEN,
                    "exam_code": exam.code,
                    "exam_slug": exam.slug,
                    "provider_slug": exam.provider,
                    "stem": question.stem[:400],
                    "question_retired": question.retired,
                }
            )
        return Response({**summary_of(mine), "results": results})


def summary_of(mine):
    return {
        "unseen": sum(flag.status != flag_store.STATUS_OPEN and not flag.seen_at for flag in mine),
        "open": sum(flag.status == flag_store.STATUS_OPEN for flag in mine),
    }


class FlagsSeen(APIView):
    def post(self, request):
        for flag in flag_store.list_for_user(request.user.id):
            if flag.status != flag_store.STATUS_OPEN and not flag.seen_at:
                flag_store.update_flag(flag, lambda stored: setattr(stored, "seen_at", stored.seen_at or now_iso()))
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
        require_maintainer(Permissions(request.user), exam_slug, "Only maintainers of this exam can answer flags.")
        question, exam = load_question(f"{exam_slug}.{flag.number}")
        data = body(request)
        resolved = flags.resolve(flag, question, request.user, data)
        return Response(
            {
                "flag": flag_data(resolved, show_user=True),
                "question": question_data(question, exam, panels_of(exam_slug, [question]), Permissions(request.user)),
            }
        )


class ReviewFlags(APIView):
    """Open flags of the exams the user maintains, one card per question and kind."""

    def get(self, request):
        permissions = Permissions(request.user)
        if not permissions.is_admin and not permissions.maintained_slugs:
            raise PermissionDenied("Only maintainers can review flags.")
        exams = {exam.slug: exam for exam in permissions.maintained_exams()}
        wanted = request.query_params.get("exam")
        groups = flags.open_groups(
            {
                slug: exams[slug]
                for slug in sorted(exams, key=lambda slug: exams[slug].code)
                if not wanted or slug == wanted
            }
        )
        full = questions.fetch((slug, number) for slug, number, _ in groups)
        panels, results = panels_for(full.values()), []
        for (slug, number, kind), items in groups.items():
            question = full.get((slug, number))
            if question is None or question.deleted_at:
                continue
            exam = exams[slug]
            results.append(
                {
                    "question": question_data(question, exam, panels.get(slug, {}), permissions),
                    "exam_slug": slug,
                    "exam_code": exam.code,
                    "provider_slug": exam.provider,
                    "kind": kind,
                    "flag_id": flag_store.public_id(items[0]),
                    "flags": [flag_data(item, show_user=True) for item in items],
                }
            )
        counts = count_by(({"exam": result["exam_slug"]} for result in results), "exam")
        return Response(
            {"count": len(results), "results": results, "exams": exam_filter_list(exams, counts, with_areas=False)}
        )


class BadgesView(APIView):
    """The counts behind the menu badges, fetched apart from /me/ because they scan flags."""

    def get(self, request):
        permissions = Permissions(request.user)
        maintained = {exam.slug: exam for exam in permissions.maintained_exams()}
        unseen = [
            flag
            for flag in flag_store.list_for_user(request.user.id)
            if flag.status != flag_store.STATUS_OPEN and not flag.seen_at
        ]
        exams = {exam.slug: exam for exam in catalog.list_exams()} if unseen else {}
        return Response(
            {"flag_review_count": len(flags.open_groups(maintained)), "unseen_flags": len(flags.live(unseen, exams))}
        )
