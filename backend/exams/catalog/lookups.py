from rest_framework.exceptions import NotFound

from exams.store import catalog


def load_exam(slug):
    exam = catalog.get_exam(slug)
    if exam is None:
        raise NotFound("Exam not found.")
    return exam


def load_provider(slug):
    provider = catalog.get_provider(slug)
    if provider is None:
        raise NotFound("Provider not found.")
    return provider
