from datetime import datetime, timedelta, timezone

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from config.system_config import setting
from exams.accounts.permissions import IsAppAdmin
from exams.store import catalog, questions
from exams.store import users as user_store
from exams.store.records import ROLES, STATUS_UNVERIFIED, STATUS_VERIFIED

WEEKS_OF_ACTIVITY = setting("stats", "weeks_of_activity")
LEADER_COUNT = setting("stats", "leader_count")


def week_start(iso_text):
    day = datetime.fromisoformat(iso_text).astimezone(timezone.utc).date()
    return day - timedelta(days=day.weekday())


def weekly_counts(rows, column, start):
    counts = {}
    for row in rows:
        week = week_start(row[column])
        if week >= start:
            counts[week] = counts.get(week, 0) + 1
    return counts


def leaders(rows, column, names):
    counts = {}
    for row in rows:
        counts[row[column]] = counts.get(row[column], 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:LEADER_COUNT]
    return [{"username": username, "name": names.get(username, username), "count": count} for username, count in ranked]


class StatsView(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        users, providers, exams = user_store.list_users(), catalog.list_providers(), catalog.list_exams()
        names = {user.username: user.shown_name for user in users}
        live = {exam.slug for exam in exams}
        submitted = [row for row in questions.scan(where="created_by ne ''") if row["exam"] in live]
        verified = [row for row in questions.scan(where="verified_at ne ''") if row["exam"] in live]
        total = sum(exam.counts["questions"] for exam in exams)
        today = datetime.now(timezone.utc).date()
        this_week = today - timedelta(days=today.weekday())
        weeks = [this_week - timedelta(weeks=offset) for offset in reversed(range(WEEKS_OF_ACTIVITY))]
        submitted_weeks, verified_weeks = (
            weekly_counts(submitted, "created_at", weeks[0]),
            weekly_counts(verified, "verified_at", weeks[0]),
        )
        queue = sorted(
            (exam for exam in exams if exam.counts[STATUS_UNVERIFIED]),
            key=lambda exam: (-exam.counts[STATUS_UNVERIFIED], exam.code),
        )
        return Response(
            {
                "users": {"total": len(users), **{role: sum(user.role == role for user in users) for role in ROLES}},
                "questions": {
                    "total": total,
                    "verified": sum(exam.counts[STATUS_VERIFIED] for exam in exams),
                    "unverified": sum(exam.counts[STATUS_UNVERIFIED] for exam in exams),
                    "imported": total - len(submitted),
                    "submitted": len(submitted),
                },
                "activity": [
                    {
                        "week": week.isoformat(),
                        "submitted": submitted_weeks.get(week, 0),
                        "verified": verified_weeks.get(week, 0),
                    }
                    for week in weeks
                ],
                "top_contributors": leaders(submitted, "created_by", names),
                "top_reviewers": leaders([row for row in verified if row["verified_by"]], "verified_by", names),
                "review_queue": [
                    {
                        "exam": exam.slug,
                        "code": exam.code,
                        "provider": exam.provider,
                        "count": exam.counts[STATUS_UNVERIFIED],
                    }
                    for exam in queue
                ],
                "providers": [
                    {
                        "slug": provider.slug,
                        "name": provider.name,
                        "exams": len(owned),
                        "questions": sum(exam.counts["questions"] for exam in owned),
                    }
                    for provider in providers
                    for owned in [[exam for exam in exams if exam.provider == provider.slug]]
                ],
            }
        )
