from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify
from rest_framework import generics, serializers
from rest_framework.permissions import BasePermission, IsAuthenticated

from .models import Area, Exam, Profile, Provider
from .permissions import is_admin, role_of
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

    class Meta:
        model = get_user_model()
        fields = ["id", "username", "role", "maintained_exams"]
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
