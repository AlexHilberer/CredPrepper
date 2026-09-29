import json
import os
import re
from datetime import datetime, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings
from azure.storage.queue import QueueServiceClient

CHUNK_CHARS = 30_000
CHUNK_PROPERTY = re.compile(r"d\d\d")
VISIBILITY_SECONDS = 30 * 60


def service(client_class, kind):
    connection = os.environ.get("STORAGE_CONNECTION_STRING")
    if connection:
        return client_class.from_connection_string(connection)
    return client_class(f"https://{os.environ['STORAGE_ACCOUNT_NAME']}.{kind}.core.windows.net", credential=DefaultAzureCredential())


class Storage:
    """The few storage operations the worker needs; names match the site's (STORAGE_PREFIX included)."""

    def __init__(self):
        prefix = os.environ.get("STORAGE_PREFIX", "")
        self.queue = service(QueueServiceClient, "queue").get_queue_client(f"{prefix}export-requests".lower())
        self.table = service(TableServiceClient, "table").get_table_client(f"{prefix}exports")
        self.container = service(BlobServiceClient, "blob").get_container_client(f"{prefix}exports".lower())

    def receive(self):
        return next(iter(self.queue.receive_messages(max_messages=1, visibility_timeout=VISIBILITY_SECONDS)), None)

    def delete_message(self, message):
        self.queue.delete_message(message)

    def update_record(self, exam, key, **changes):
        """Read-modify-write of the site's export record (a JSON document spread over d00, d01, ... properties)."""
        try:
            entity = self.table.get_entity(exam, key)
        except ResourceNotFoundError:
            return
        chunks = sorted(name for name in entity if CHUNK_PROPERTY.fullmatch(name))
        record = {**json.loads("".join(entity[name] for name in chunks)), **changes}
        text = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        updated = {"PartitionKey": exam, "RowKey": key}
        for index in range(0, max(len(text), 1), CHUNK_CHARS):
            updated[f"d{index // CHUNK_CHARS:02d}"] = text[index:index + CHUNK_CHARS]
        self.table.upsert_entity(updated, mode="replace")

    def upload_pdf(self, provider, exam, key, pdf):
        self.container.upload_blob(f"{provider}/{exam}/{key}.pdf", pdf, overwrite=True, content_settings=ContentSettings(content_type="application/pdf"))


def now_iso():
    return datetime.now(timezone.utc).isoformat()
