from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .admin_api import AdminOnlyForWrites, IsAppAdmin, ExamCreateSerializer, ProviderCreateSerializer
from .models import ContextPanel, Exam, Provider, Question
from .permissions import Permissions
from .question_validation import validate_submission
from .serializers import (
    NO_AREA,
    NO_CONTEXT,
    ExamDetailSerializer,
    ExamSerializer,
    ExamUpdateSerializer,
    ExamWithProviderSerializer,
    ProviderSerializer,
    QuestionSerializer,
    ReviewQuestionSerializer,
)
from .submissions import create_submission, update_submission, verify_question

QUESTION_RELATIONS = ["panel", "area", "created_by", "verified_by"]


def is_verified_only(request):
    return request.query_params.get("verified_only") == "1"


def counted_questions(request):
    only_verified = Q(questions__status=Question.Status.VERIFIED) if is_verified_only(request) else Q()
    return Count("questions", filter=only_verified)


class QuestionPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class PermissionsContextMixin:
    def get_serializer_context(self):
        return {**super().get_serializer_context(), "permissions": Permissions(self.request.user)}


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


class ProviderList(AdminOnlyForWrites, generics.ListCreateAPIView):
    pagination_class = None

    def get_serializer_class(self):
        return ProviderCreateSerializer if self.request.method == "POST" else ProviderSerializer
    queryset = Provider.objects.annotate(exam_count=Count("exams", distinct=True), question_count=Count("exams__questions")).order_by("name")


class ProviderDetail(generics.DestroyAPIView):
    queryset = Provider.objects.all()
    lookup_field = "slug"
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def perform_destroy(self, provider):
        provider.logo.delete(save=False)
        provider.delete()


class ProviderExamList(generics.ListAPIView):
    serializer_class = ExamSerializer
    pagination_class = None

    def get_queryset(self):
        provider = get_object_or_404(Provider, slug=self.kwargs["slug"])
        return provider.exams.annotate(question_count=Count("questions"))


class ExamList(AdminOnlyForWrites, generics.ListCreateAPIView):
    pagination_class = None

    def get_serializer_class(self):
        return ExamCreateSerializer if self.request.method == "POST" else ExamWithProviderSerializer
    queryset = Exam.objects.select_related("provider").annotate(question_count=Count("questions"))


class ExamDetail(PermissionsContextMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ExamDetailSerializer
    lookup_field = "slug"
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Exam.objects.select_related("provider").annotate(question_count=counted_questions(self.request))

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "verified_only": is_verified_only(self.request)}

    def partial_update(self, request, slug):
        exam = self.get_object()
        permissions = Permissions(request.user)
        if not permissions.can_maintain(exam.id):
            raise PermissionDenied("Only maintainers of this exam can edit it.")
        if "is_retired" in request.data and not permissions.is_admin:
            raise PermissionDenied("Only admins can retire exams.")
        serializer = ExamUpdateSerializer(exam, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.retrieve(request, slug=slug)

    def perform_destroy(self, exam):
        if not Permissions(self.request.user).is_admin:
            raise PermissionDenied("Only admins can delete exams.")
        exam.delete()


class ExamQuestionList(PermissionsContextMixin, generics.ListCreateAPIView):
    serializer_class = QuestionSerializer
    pagination_class = QuestionPagination

    def create(self, request, slug):
        exam = get_object_or_404(Exam, slug=slug)
        question = create_submission(exam, validate_submission(exam, request.data), request.user)
        return Response(self.get_serializer(question).data, status=201)

    def get_queryset(self):
        exam = get_object_or_404(Exam, slug=self.kwargs["slug"])
        questions = exam.questions.select_related(*QUESTION_RELATIONS)
        if is_verified_only(self.request):
            questions = questions.filter(status=Question.Status.VERIFIED)
        areas = self.request.query_params.getlist("area")
        if areas:
            questions = questions.filter(area_filter(areas))
        contexts = self.request.query_params.getlist("context")
        if contexts:
            questions = questions.filter(context_filter(contexts))
        types = self.request.query_params.getlist("type")
        if types:
            unknown = [question_type for question_type in types if question_type not in Question.Type.values]
            if unknown:
                raise ValidationError({"type": f"Unknown type {unknown}; expected any of {Question.Type.values}"})
            questions = questions.filter(type__in=types)
        return questions


class QuestionDetail(PermissionsContextMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = QuestionSerializer
    queryset = Question.objects.select_related("exam", *QUESTION_RELATIONS)
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def partial_update(self, request, pk):
        question = self.get_object()
        if not Permissions(request.user).can_edit_question(question):
            raise PermissionDenied("You can edit your own unverified questions, or any question of an exam you maintain.")
        update_submission(question, validate_submission(question.exam, request.data), request.user)
        return Response(self.get_serializer(question).data)

    def perform_destroy(self, question):
        if not Permissions(self.request.user).can_maintain(question.exam_id):
            raise PermissionDenied("Only maintainers of this exam can delete questions.")
        question.delete()


class QuestionVerify(PermissionsContextMixin, generics.GenericAPIView):
    serializer_class = QuestionSerializer
    queryset = Question.objects.select_related("exam", *QUESTION_RELATIONS)

    def post(self, request, pk):
        question = self.get_object()
        if not Permissions(request.user).can_maintain(question.exam_id):
            raise PermissionDenied("Only maintainers of this exam can verify questions.")
        return Response(self.get_serializer(verify_question(question, request.user)).data)


class ReviewList(PermissionsContextMixin, generics.ListAPIView):
    """Unverified questions of the exams the user maintains, oldest first."""

    serializer_class = ReviewQuestionSerializer
    pagination_class = QuestionPagination

    def unverified(self):
        exams = Permissions(self.request.user).maintained_exams()
        return Question.objects.filter(status=Question.Status.UNVERIFIED, exam__in=exams)

    def get_queryset(self):
        questions = self.unverified().select_related("exam__provider", *QUESTION_RELATIONS).order_by("created_at", "id")
        exam_slug = self.request.query_params.get("exam")
        return questions.filter(exam__slug=exam_slug) if exam_slug else questions

    def list(self, request):
        permissions = Permissions(request.user)
        if not permissions.is_admin and not permissions.maintained_exam_ids:
            raise PermissionDenied("Only maintainers can review questions.")
        response = super().list(request)
        counts = self.unverified().values("exam__slug", "exam__code").annotate(count=Count("id")).order_by("exam__code")
        response.data["exams"] = [{"slug": row["exam__slug"], "code": row["exam__code"], "count": row["count"]} for row in counts]
        return response


def area_filter(areas):
    unknown = [area for area in areas if area != NO_AREA and not area.isdigit()]
    if unknown:
        raise ValidationError({"area": f"Unknown area {unknown}; expected area ids or {NO_AREA!r}"})
    condition = Q(area_id__in=[int(area) for area in areas if area != NO_AREA])
    if NO_AREA in areas:
        condition |= Q(area__isnull=True)
    return condition


def context_filter(contexts):
    allowed = [*ContextPanel.Kind.values, NO_CONTEXT]
    unknown = [context for context in contexts if context not in allowed]
    if unknown:
        raise ValidationError({"context": f"Unknown context {unknown}; expected any of {allowed}"})
    condition = Q(panel__kind__in=[context for context in contexts if context != NO_CONTEXT])
    if NO_CONTEXT in contexts:
        condition |= Q(panel__isnull=True)
    return condition
