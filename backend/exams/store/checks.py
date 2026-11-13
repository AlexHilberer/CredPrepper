from exams.store.clients import table
from exams.store.documents import decode, encode
from exams.store.records import QuestionCheck
from exams.store.tables import delete_partition, get_record

CHECKS = "qchecks"


def row_key(number):
    return f"{number:06d}"


def get_check(exam_slug, number):
    return get_record(CHECKS, exam_slug, row_key(number), QuestionCheck)


def save_check(record):
    table(CHECKS).upsert_entity(encode(record.exam, row_key(record.number), record.to_dict()), mode="replace")


def list_checks(exam_slug):
    rows = table(CHECKS).query_entities("PartitionKey eq @exam", parameters={"exam": exam_slug})
    return sorted((QuestionCheck.from_dict(decode(row)) for row in rows), key=lambda check: check.number)


def delete_for_exam(exam_slug):
    delete_partition(CHECKS, exam_slug)
