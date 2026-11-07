import json

from azure.core.exceptions import ResourceNotFoundError

from config.system_config import setting
from exams.store.clients import table
from exams.store.concurrency import modify_record
from exams.store.documents import decode, encode
from exams.store.records import Progress, now_iso

PROGRESS = "progress"


def get_progress(user_id, exam_slug):
    try:
        return Progress.from_dict(decode(table(PROGRESS).get_entity(user_id, exam_slug)))
    except ResourceNotFoundError:
        return Progress(user=user_id, exam=exam_slug)


def save_progress(progress):
    table(PROGRESS).upsert_entity(encode(progress.user, progress.exam, progress.to_dict()), mode="replace")


MAX_RESPONSES_CHARS = setting("progress", "max_responses_chars")


def record_result(user_id, exam_slug, number, correct, total, response=None, forget_response=False):
    """Store one checked question; concurrent saves of other questions are kept."""

    def change(saved):
        saved.results[str(number)] = [correct, total]
        if forget_response:
            saved.responses.pop(str(number), None)
        elif (
            response is not None and len(json.dumps(saved.responses)) + len(json.dumps(response)) <= MAX_RESPONSES_CHARS
        ):
            saved.responses[str(number)] = response
        saved.last_number, saved.updated_at = number, now_iso()

    modify_record(
        table(PROGRESS), user_id, exam_slug, Progress, change, create=lambda: Progress(user=user_id, exam=exam_slug)
    )


def list_progress(user_id):
    """One person's progress in every exam they started."""
    return [
        Progress.from_dict(decode(row))
        for row in table(PROGRESS).query_entities("PartitionKey eq @user", parameters={"user": user_id})
    ]


def delete_progress(user_id, exam_slug):
    try:
        table(PROGRESS).delete_entity(user_id, exam_slug)
    except ResourceNotFoundError:
        pass


def delete_for_exam(exam_slug):
    """Every user's progress in one exam (rows are keyed by user, then exam)."""
    rows = table(PROGRESS).query_entities(
        "RowKey eq @exam", parameters={"exam": exam_slug}, select=["PartitionKey", "RowKey"]
    )
    for row in list(rows):
        delete_progress(row["PartitionKey"], row["RowKey"])


def forget_question(exam_slug, number):
    """Drop one question from everybody's progress (rows are keyed by user, then exam)."""
    rows = table(PROGRESS).query_entities("RowKey eq @exam", parameters={"exam": exam_slug})
    for row in list(rows):
        saved = Progress.from_dict(decode(row))
        if str(number) in saved.results or saved.last_number == number:
            saved.results.pop(str(number), None)
            saved.responses.pop(str(number), None)
            saved.last_number = 0 if saved.last_number == number else saved.last_number
            save_progress(saved)
