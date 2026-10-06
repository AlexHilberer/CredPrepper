from azure.core.exceptions import ResourceNotFoundError

from .clients import table
from .documents import decode, encode
from .records import Attempt

ATTEMPTS = "attempts"


def row_key(user_id, attempt_id):
    return f"{user_id}|{attempt_id}"


def save_attempt(attempt):
    table(ATTEMPTS).upsert_entity(encode(attempt.exam, row_key(attempt.user, attempt.id), attempt.to_dict()), mode="replace")


def list_attempts(user_id, exam_slug):
    """The user's attempts at an exam, newest first (rows are `<user>|<id>`; `}` sorts right after `|`)."""
    rows = table(ATTEMPTS).query_entities(
        "PartitionKey eq @exam and RowKey ge @low and RowKey lt @high",
        parameters={"exam": exam_slug, "low": f"{user_id}|", "high": f"{user_id}}}"},
    )
    return sorted((Attempt.from_dict(decode(row)) for row in rows), key=lambda attempt: attempt.id, reverse=True)


def delete_attempt(user_id, exam_slug, attempt_id):
    try:
        table(ATTEMPTS).delete_entity(exam_slug, row_key(user_id, attempt_id))
    except ResourceNotFoundError:
        pass


def delete_attempts(user_id, exam_slug):
    for attempt in list_attempts(user_id, exam_slug):
        delete_attempt(user_id, exam_slug, attempt.id)
