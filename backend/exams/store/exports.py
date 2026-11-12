import json

from exams.store.clients import queue, table
from exams.store.documents import decode, encode
from exams.store.records import ExportRecord
from exams.store.tables import delete_partition, get_record

EXPORTS = "exports"
QUEUE = "export-requests"


def get_export(exam_slug, key):
    return get_record(EXPORTS, exam_slug, key, ExportRecord)


def all_exports():
    """Every export record, keyed by (exam, key), in one query."""
    rows = table(EXPORTS).query_entities("PartitionKey ne ''")
    records = [ExportRecord.from_dict(decode(row)) for row in rows]
    return {(record.exam, record.key): record for record in records}


def save_export(record):
    table(EXPORTS).upsert_entity(encode(record.exam, record.key, record.to_dict()), mode="replace")


def enqueue(message):
    queue(QUEUE).send_message(json.dumps(message))


def pdf_name(provider_slug, exam_slug, key):
    return f"{provider_slug}/{exam_slug}/{key}.pdf"


def delete_for_exam(exam_slug):
    delete_partition(EXPORTS, exam_slug)
