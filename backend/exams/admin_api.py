from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import TruncWeek
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import generics, serializers
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Area, Exam, Profile, Provider, Question
from .permissions import display_name, is_admin, role_of
from .uploads import validated_image_extension


class IsAppAdmin(BasePermission):
    message = "Only admins can do this."

    def has_permission(self, request, view):
        return is_admin(request.user)


class AdminOnlyForWrites:
    """List views stay open to every user; creating needs the admin role."""

    def get_permissions(self):
        return [IsAuthenticated(), IsAppAdmin()] if self.request.method == "POST" else super().get_permissions()


class ProviderCreateSerializer(serializers.ModelSerializer):
    logo = serializers.FileField(required=False)

    class Meta:
        model = Provider
        fields = ["name", "slug", "website_url", "logo"]
        read_only_fields = ["slug"]

    def validate_name(self, name):
        if not slugify(name) or Provider.objects.filter(slug=slugify(name)).exists():
            raise serializers.ValidationError("A provider with this name already exists.")
        return name

    def validate_logo(self, logo):
        try:
            self.logo_extension = validated_image_extension(logo)
        except ValueError as refusal:
            raise serializers.ValidationError(str(refusal)) from refusal
        return logo

    def create(self, data):
        logo = data.pop("logo", None)
        provider = Provider(slug=slugify(data["name"]), **data)
        if logo:
            provider.logo.save(f"{uuid4().hex}.{self.logo_extension}", logo, save=False)
        provider.save()
        return provider

    def to_representation(self, provider):
        return {"slug": provider.slug, "name": provider.name, "website_url": provider.website_url, "logo_url": provider.logo.url if provider.logo else None}


class ExamCreateSerializer(serializers.ModelSerializer):
    provider = serializers.SlugRelatedField(
        slug_field="slug", queryset=Provider.objects.all(), error_messages={"null": "Choose a provider.", "does_not_exist": "Choose a provider."},
    )
    areas = serializers.ListField(child=serializers.CharField(max_length=255), allow_empty=False, write_only=True)

    class Meta:
        model = Exam
        fields = ["provider", "code", "slug", "title", "description", "official_url", "areas"]
        read_only_fields = ["slug"]

    def validate_code(self, code):
        if not slugify(code) or Exam.objects.filter(slug=slugify(code)).exists():
            raise serializers.ValidationError("An exam with this code already exists.")
        return code

    def validate_areas(self, areas):
        names = [name.strip() for name in areas]
        if len({name.lower() for name in names}) != len(names):
            raise serializers.ValidationError("Area names must be distinct.")
        return names

    @transaction.atomic
    def create(self, data):
        areas = data.pop("areas")
        exam = Exam.objects.create(slug=slugify(data["code"]), **data)
        Area.objects.bulk_create([Area(exam=exam, name=name, position=position) for position, name in enumerate(areas)])
        return exam


class UserSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=Profile.Role.choices, required=False)
    maintained_exams = serializers.SlugRelatedField(many=True, slug_field="slug", queryset=Exam.objects.all(), required=False)
    display_name = serializers.SerializerMethodField()

    def get_display_name(self, user):
        return display_name(user)

    class Meta:
        model = get_user_model()
        fields = ["id", "username", "display_name", "role", "maintained_exams"]
        read_only_fields = ["username"]

    def to_representation(self, user):
        return {**super().to_representation(user), "role": role_of(user)}

    def validate_role(self, role):
        if self.instance == self.context["request"].user and role != role_of(self.instance):
            raise serializers.ValidationError("You cannot change your own role.")
        return role

    def update(self, user, data):
        if "role" in data:
            Profile.objects.update_or_create(user=user, defaults={"role": data["role"]})
        if "maintained_exams" in data:
            user.maintained_exams.set(data["maintained_exams"])
        return user


class UserList(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]
    serializer_class = UserSerializer
    pagination_class = None
    queryset = get_user_model().objects.select_related("profile").prefetch_related("maintained_exams").order_by("username")


class UserUpdate(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]
    serializer_class = UserSerializer
    queryset = get_user_model().objects.all()
    http_method_names = ["patch"]


WEEKS_OF_ACTIVITY = 12
LEADER_COUNT = 5


def weekly_counts(queryset, date_field, start):
    rows = queryset.filter(**{f"{date_field}__gte": start}).annotate(week=TruncWeek(date_field)).values("week").annotate(count=Count("id"))
    return {row["week"].date(): row["count"] for row in rows}


def leaders(queryset, user_field):
    rows = queryset.exclude(**{user_field: None}).values(f"{user_field}__username", f"{user_field}__first_name").annotate(count=Count("id")).order_by("-count", f"{user_field}__username")
    return [{"username": row[f"{user_field}__username"], "name": row[f"{user_field}__first_name"] or row[f"{user_field}__username"], "count": row["count"]} for row in rows[:LEADER_COUNT]]


class StatsView(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        questions = Question.objects.all()
        roles = dict(Profile.objects.values_list("role").annotate(count=Count("id")))
        this_week = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        weeks = [this_week - timedelta(weeks=offset) for offset in reversed(range(WEEKS_OF_ACTIVITY))]
        submitted = weekly_counts(questions.exclude(created_by=None), "created_at", weeks[0])
        verified = weekly_counts(questions, "verified_at", weeks[0])
        unverified = questions.filter(status=Question.Status.UNVERIFIED)
        queue = unverified.values("exam__slug", "exam__code", "exam__provider__slug").annotate(count=Count("id")).order_by("-count", "exam__code")
        providers = Provider.objects.annotate(exam_count=Count("exams", distinct=True), question_count=Count("exams__questions")).order_by("name")
        return Response({
            "users": {"total": get_user_model().objects.count(), **{role: roles.get(role, 0) for role in Profile.Role.values}},
            "questions": {
                "total": questions.count(),
                "verified": questions.filter(status=Question.Status.VERIFIED).count(),
                "unverified": unverified.count(),
                "imported": questions.filter(created_by=None).count(),
                "submitted": questions.exclude(created_by=None).count(),
            },
            "activity": [{"week": week.isoformat(), "submitted": submitted.get(week, 0), "verified": verified.get(week, 0)} for week in weeks],
            "top_contributors": leaders(questions, "created_by"),
            "top_reviewers": leaders(questions, "verified_by"),
            "review_queue": [{"exam": row["exam__slug"], "code": row["exam__code"], "provider": row["exam__provider__slug"], "count": row["count"]} for row in queue],
            "providers": [{"slug": provider.slug, "name": provider.name, "exams": provider.exam_count, "questions": provider.question_count} for provider in providers],
        })
