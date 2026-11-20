from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler

from exams.core.errors import BudgetBlocked, DocumentTooLarge, QuestionChanged, UpdateConflict


class ContentTooLarge(APIException):
    status_code = 413
    default_detail = "This content is too large to store."


class TemporarilyUnavailable(APIException):
    status_code = 503
    default_detail = "The service is busy, try again."


class Conflict(APIException):
    status_code = 409
    default_detail = "This was changed by someone else in the meantime."


def handle_exception(exception, context):
    """DRF's handler, plus a 413 for content that does not fit into one stored document and a 503 for
    saves that kept colliding, and a 503 with the reason when the model budget is used up.
    """
    if isinstance(exception, DocumentTooLarge):
        exception = ContentTooLarge()
    elif isinstance(exception, QuestionChanged):
        exception = Conflict(
            "This question was changed by someone else while you were looking at it. Reload it to see their version."
        )
    elif isinstance(exception, BudgetBlocked):
        exception = TemporarilyUnavailable(str(exception))
    elif isinstance(exception, UpdateConflict):
        exception = TemporarilyUnavailable("Another change was saved at the same time; try again.")
    return exception_handler(exception, context)
