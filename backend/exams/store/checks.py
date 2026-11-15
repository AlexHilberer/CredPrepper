from exams.store.records import QuestionCheck
from exams.store.tables import delete_partition, get_record, list_records, number_key, save_record

CHECKS = "qchecks"


def get_check(exam_slug, number):
    return get_record(CHECKS, exam_slug, number_key(number), QuestionCheck)


def save_check(record):
    save_record(CHECKS, record.exam, number_key(record.number), record)


def list_checks(exam_slug):
    return sorted(list_records(CHECKS, exam_slug, QuestionCheck), key=lambda check: check.number)


def delete_for_exam(exam_slug):
    delete_partition(CHECKS, exam_slug)
