from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueServiceClient
from django.conf import settings

TABLES = [
    "providers",
    "exams",
    "panels",
    "questions",
    "users",
    "exports",
    "progress",
    "attempts",
    "flags",
    "embeddings",
    "qchecks",
    "imports",
    "importitems",
    "mcpclients",
    "mcpstates",
    "mcpcodes",
    "mcptokens",
]
CONTAINERS = ["media", "uploads", "exports", "imports", "backups"]
QUEUES = ["export-requests", "import-jobs", "import-commit", "import-embed", "verify-requests"]


def account_url(service):
    return f"https://{settings.STORAGE_ACCOUNT_NAME}.{service}.core.windows.net"


_clients = {}


def cached_client(kind, from_connection_string, from_account):
    """One client per service and account for the whole process, so connections and credentials are reused."""
    key = (kind, settings.STORAGE_CONNECTION_STRING, settings.STORAGE_ACCOUNT_NAME)
    if key not in _clients:
        _clients[key] = (
            from_connection_string(settings.STORAGE_CONNECTION_STRING)
            if settings.STORAGE_CONNECTION_STRING
            else from_account()
        )
    return _clients[key]


def table_service():
    return cached_client(
        "table",
        TableServiceClient.from_connection_string,
        lambda: TableServiceClient(account_url("table"), credential=DefaultAzureCredential()),
    )


def blob_service():
    return cached_client(
        "blob",
        BlobServiceClient.from_connection_string,
        lambda: BlobServiceClient(account_url("blob"), credential=DefaultAzureCredential()),
    )


def queue_service():
    return cached_client(
        "queue",
        QueueServiceClient.from_connection_string,
        lambda: QueueServiceClient(account_url("queue"), credential=DefaultAzureCredential()),
    )


def table_name(name):
    return f"{settings.STORAGE_PREFIX}{name}"


def container_name(name):
    return f"{settings.STORAGE_PREFIX}{name}".lower().replace("_", "-")


def table(name):
    return table_service().get_table_client(table_name(name))


def queue(name):
    return queue_service().get_queue_client(container_name(name))


def container(name):
    return blob_service().get_container_client(container_name(name))


def create_storage():
    for name in TABLES:
        table_service().create_table_if_not_exists(table_name(name))
    for name in CONTAINERS:
        try:
            blob_service().create_container(container_name(name))
        except ResourceExistsError:
            pass
    for name in QUEUES:
        try:
            queue_service().create_queue(container_name(name))
        except ResourceExistsError:
            pass
