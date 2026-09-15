from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import ContextPanel, Exam, Provider
from .serializers import (
    NO_CONTEXT,
    ExamDetailSerializer,
    ExamSerializer,
    ExamWithProviderSerializer,
    ProviderSerializer,
    QuestionSerializer,
)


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
    queryset = Provider.objects.annotate(exam_count=Count("exams"), question_count=Sum("exams__question_count")).order_by("name")


class ProviderExamList(generics.ListAPIView):
    serializer_class = ExamSerializer
    pagination_class = None

    def get_queryset(self):
        provider = get_object_or_404(Provider, slug=self.kwargs["slug"])
        return provider.exams.all()


class ExamList(generics.ListAPIView):
    serializer_class = ExamWithProviderSerializer
    pagination_class = None
    queryset = Exam.objects.select_related("provider")


class ExamDetail(generics.RetrieveAPIView):
    serializer_class = ExamDetailSerializer
    queryset = Exam.objects.select_related("provider")
    lookup_field = "slug"


class ExamQuestionList(generics.ListAPIView):
    serializer_class = QuestionSerializer
    pagination_class = QuestionPagination

    def get_queryset(self):
        exam = get_object_or_404(Exam, slug=self.kwargs["slug"])
        questions = exam.questions.select_related("panel")
        topics = self.request.query_params.getlist("topic")
        if topics:
            questions = questions.filter(topic__in=topics)
        contexts = self.request.query_params.getlist("context")
        if contexts:
            questions = questions.filter(context_filter(contexts))
        return questions


def context_filter(contexts):
    allowed = [*ContextPanel.Kind.values, NO_CONTEXT]
    unknown = [context for context in contexts if context not in allowed]
    if unknown:
        raise ValidationError({"context": f"Unknown context {unknown}; expected any of {allowed}"})
    condition = Q(panel__kind__in=[context for context in contexts if context != NO_CONTEXT])
    if NO_CONTEXT in contexts:
        condition |= Q(panel__isnull=True)
    return condition
