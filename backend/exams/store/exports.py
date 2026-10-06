import json

from azure.core.exceptions import ResourceNotFoundError

from .catalog import get_record, list_records
from .clients import queue, table
from .documents import decode, encode
from .records import ExportRecord

EXPORTS = "exports"
QUEUE = "export-requests"


def get_export(exam_slug, key):
    return get_record(EXPORTS, exam_slug, key, ExportRecord)


def list_exports(exam_slug):
    return list_records(EXPORTS, exam_slug, ExportRecord)


def all_exports():
    """Every export record, keyed by (exam, key), in one query."""
    rows = table(EXPORTS).query_entities("PartitionKey ne ''")
    records = [ExportRecord.from_dict(decode(row)) for row in rows]
    return {(record.exam, record.key): record for record in records}


def save_export(record):
    table(EXPORTS).upsert_entity(encode(record.exam, record.key, record.to_dict()), mode="replace")


def delete_exports(exam_slug):
    for record in list_exports(exam_slug):
        try:
            table(EXPORTS).delete_entity(record.exam, record.key)
        except ResourceNotFoundError:
            pass


def enqueue(message):
    queue(QUEUE).send_message(json.dumps(message))


def pdf_name(provider_slug, exam_slug, key):
    return f"{provider_slug}/{exam_slug}/{key}.pdf"
