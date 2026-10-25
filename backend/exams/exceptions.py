from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler

from .store.concurrency import UpdateConflict
from .store.documents import DocumentTooLarge


class ContentTooLarge(APIException):
    status_code = 413
    default_detail = "This content is too large to store."


class TemporarilyUnavailable(APIException):
    status_code = 503
    default_detail = "The service is busy, try again."


def handle_exception(exception, context):
    """DRF's handler, plus a 413 for content that does not fit into one stored document and a 503 for saves that kept colliding."""
    if isinstance(exception, DocumentTooLarge):
        exception = ContentTooLarge()
    elif isinstance(exception, UpdateConflict):
        exception = TemporarilyUnavailable("Another change was saved at the same time; try again.")
    return exception_handler(exception, context)
