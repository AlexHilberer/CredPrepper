from datetime import datetime, timedelta, timezone

from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .store import catalog, questions
from .store.records import ROLES, STATUS_UNVERIFIED, STATUS_VERIFIED, Exam, Provider
from .uploads import store_image, validated_image_extension

MAX_DESCRIPTION = 10_000


class IsAppAdmin(BasePermission):
    message = "Only admins can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin


class AdminOnlyForWrites:
    """List views stay open to every user; creating needs the admin role."""

    def get_permissions(self):
        return [IsAuthenticated(), IsAppAdmin()] if self.request.method == "POST" else super().get_permissions()


class ProviderCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    website_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    logo = serializers.FileField(required=False)

    def validate_name(self, name):
        if not slugify(name) or catalog.get_provider(slugify(name), include_deleted=True):
            raise serializers.ValidationError("A provider with this name already exists.")
        return name

    def validate_logo(self, logo):
        try:
            self.logo_extension = validated_image_extension(logo)
        except ValueError as refusal:
            raise serializers.ValidationError(str(refusal)) from refusal
        return logo

    def create(self, data):
        logo = data.get("logo")
        provider = Provider(slug=slugify(data["name"]), name=data["name"], website_url=data.get("website_url", ""))
        if logo:
            provider.logo = store_image(logo, "providers", self.logo_extension)
        catalog.save_provider(provider)
        return provider


class ExamCreateSerializer(serializers.Serializer):
    provider = serializers.CharField(error_messages={"blank": "Choose a provider.", "required": "Choose a provider.", "null": "Choose a provider."})
    code = serializers.CharField(max_length=120)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=MAX_DESCRIPTION, required=False, allow_blank=True)
    official_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    areas = serializers.ListField(child=serializers.CharField(max_length=255), allow_empty=False)

    def validate_provider(self, slug):
        if catalog.get_provider(slug) is None:
            raise serializers.ValidationError("Choose a provider.")
        return slug

    def validate_code(self, code):
        if not slugify(code) or catalog.get_exam(slugify(code), include_deleted=True):
            raise serializers.ValidationError("An exam with this code already exists.")
        return code

    def validate_areas(self, areas):
        names = [name.strip() for name in areas]
        if len({name.lower() for name in names}) != len(names):
            raise serializers.ValidationError("Area names must be distinct.")
        return names

    def create(self, data):
        areas = [{"id": position + 1, "name": name, "position": position} for position, name in enumerate(data["areas"])]
        exam = Exam(
            provider=data["provider"], slug=slugify(data["code"]), code=data["code"], title=data["title"],
            description=data.get("description", ""), official_url=data.get("official_url", ""), areas=areas,
        )
        catalog.save_exam(exam)
        return exam


class ExamUpdateSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=MAX_DESCRIPTION, required=False, allow_blank=True)
    official_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    is_retired = serializers.BooleanField(required=False)
    level = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate_level(self, level):
        provider = catalog.get_provider(self.context["exam"].provider, include_deleted=True)
        if level and level not in (provider.levels if provider else []):
            raise serializers.ValidationError(f"Choose one of the provider's levels: {', '.join(provider.levels) if provider and provider.levels else 'none are set yet'}.")
        return level


class ProviderLevelsSerializer(serializers.Serializer):
    """The provider's ordered levels; `was` names the old level of a renamed entry so its exams follow."""

    levels = serializers.ListField(child=serializers.DictField(), max_length=8)

    def validate_levels(self, entries):
        names = []
        for entry in entries:
            name = str(entry.get("name", "")).strip()
            if not name or len(name) > 40:
                raise serializers.ValidationError("Every level needs a name of at most 40 characters.")
            names.append(name)
        if len({name.lower() for name in names}) != len(names):
            raise serializers.ValidationError("Level names must be distinct.")
        return [{"name": name, "was": str(entry.get("was") or name)} for name, entry in zip(names, entries)]


class UserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ROLES, required=False)
    maintained_exams = serializers.ListField(child=serializers.CharField(), required=False)

    def validate_role(self, role):
        if self.context["user"].id == self.context["request"].user.id and role != self.context["user"].role:
            raise serializers.ValidationError("You cannot change your own role.")
        return role

    def validate_maintained_exams(self, slugs):
        known = {exam.slug for exam in catalog.list_exams()}
        unknown = [slug for slug in slugs if slug not in known]
        if unknown:
            raise serializers.ValidationError(f"Unknown exams: {', '.join(unknown)}.")
        return sorted(set(slugs))


def user_data(user):
    return {"id": user.id, "username": user.username, "display_name": user.shown_name, "role": user.role, "maintained_exams": sorted(user.maintained_exams), "last_seen_at": user.last_seen_at or None}


class UserList(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        return Response([user_data(user) for user in catalog.list_users()])


class UserUpdate(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def patch(self, request, pk):
        user = catalog.get_user(pk)
        if user is None:
            raise NotFound("User not found.")
        serializer = UserUpdateSerializer(data=request.data, partial=True, context={"request": request, "user": user})
        serializer.is_valid(raise_exception=True)
        changes = serializer.validated_data

        def apply(stored):
            stored.role = changes.get("role", stored.role)
            stored.maintained_exams = changes.get("maintained_exams", stored.maintained_exams)

        return Response(user_data(catalog.update_user(pk, apply)))


WEEKS_OF_ACTIVITY = 12
LEADER_COUNT = 5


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
        users, providers, exams = catalog.list_users(), catalog.list_providers(), catalog.list_exams()
        names = {user.username: user.shown_name for user in users}
        live = {exam.slug for exam in exams}
        submitted = [row for row in questions.scan(where="created_by ne ''") if row["exam"] in live]
        verified = [row for row in questions.scan(where="verified_at ne ''") if row["exam"] in live]
        total = sum(exam.counts["questions"] for exam in exams)
        today = datetime.now(timezone.utc).date()
        this_week = today - timedelta(days=today.weekday())
        weeks = [this_week - timedelta(weeks=offset) for offset in reversed(range(WEEKS_OF_ACTIVITY))]
        submitted_weeks, verified_weeks = weekly_counts(submitted, "created_at", weeks[0]), weekly_counts(verified, "verified_at", weeks[0])
        queue = sorted((exam for exam in exams if exam.counts[STATUS_UNVERIFIED]), key=lambda exam: (-exam.counts[STATUS_UNVERIFIED], exam.code))
        return Response({
            "users": {"total": len(users), **{role: sum(user.role == role for user in users) for role in ROLES}},
            "questions": {
                "total": total,
                "verified": sum(exam.counts[STATUS_VERIFIED] for exam in exams),
                "unverified": sum(exam.counts[STATUS_UNVERIFIED] for exam in exams),
                "imported": total - len(submitted),
                "submitted": len(submitted),
            },
            "activity": [{"week": week.isoformat(), "submitted": submitted_weeks.get(week, 0), "verified": verified_weeks.get(week, 0)} for week in weeks],
            "top_contributors": leaders(submitted, "created_by", names),
            "top_reviewers": leaders([row for row in verified if row["verified_by"]], "verified_by", names),
            "review_queue": [{"exam": exam.slug, "code": exam.code, "provider": exam.provider, "count": exam.counts[STATUS_UNVERIFIED]} for exam in queue],
            "providers": [
                {"slug": provider.slug, "name": provider.name, "exams": len(owned), "questions": sum(exam.counts["questions"] for exam in owned)}
                for provider in providers for owned in [[exam for exam in exams if exam.provider == provider.slug]]
            ],
        })
