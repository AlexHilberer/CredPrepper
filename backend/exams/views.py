from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import ContextPanel, Exam, Provider, Question
from .question_validation import validate_submission
from .serializers import (
    NO_AREA,
    NO_CONTEXT,
    ExamDetailSerializer,
    ExamSerializer,
    ExamWithProviderSerializer,
    ProviderSerializer,
    QuestionSerializer,
)
from .submissions import create_submission


def is_verified_only(request):
    return request.query_params.get("verified_only") == "1"


def counted_questions(request):
    only_verified = Q(questions__status=Question.Status.VERIFIED) if is_verified_only(request) else Q()
    return Count("questions", filter=only_verified)


class QuestionPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


class ProviderList(generics.ListAPIView):
    serializer_class = ProviderSerializer
    pagination_class = None
    queryset = Provider.objects.annotate(exam_count=Count("exams", distinct=True), question_count=Count("exams__questions")).order_by("name")


class ProviderExamList(generics.ListAPIView):
    serializer_class = ExamSerializer
    pagination_class = None

    def get_queryset(self):
        provider = get_object_or_404(Provider, slug=self.kwargs["slug"])
        return provider.exams.annotate(question_count=Count("questions"))


class ExamList(generics.ListAPIView):
    serializer_class = ExamWithProviderSerializer
    pagination_class = None
    queryset = Exam.objects.select_related("provider").annotate(question_count=Count("questions"))


class ExamDetail(generics.RetrieveAPIView):
    serializer_class = ExamDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Exam.objects.select_related("provider").annotate(question_count=counted_questions(self.request))

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "verified_only": is_verified_only(self.request)}


class ExamQuestionList(generics.ListCreateAPIView):
    serializer_class = QuestionSerializer
    pagination_class = QuestionPagination

    def create(self, request, slug):
        exam = get_object_or_404(Exam, slug=slug)
        question = create_submission(exam, validate_submission(exam, request.data), request.user)
        return Response(QuestionSerializer(question).data, status=201)

    def get_queryset(self):
        exam = get_object_or_404(Exam, slug=self.kwargs["slug"])
        questions = exam.questions.select_related("panel", "area")
        if is_verified_only(self.request):
            questions = questions.filter(status=Question.Status.VERIFIED)
        areas = self.request.query_params.getlist("area")
        if areas:
            questions = questions.filter(area_filter(areas))
        contexts = self.request.query_params.getlist("context")
        if contexts:
            questions = questions.filter(context_filter(contexts))
        return questions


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
