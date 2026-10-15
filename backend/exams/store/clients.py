from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueServiceClient
from django.conf import settings

TABLES = ["providers", "exams", "panels", "questions", "users", "exports", "progress", "attempts", "flags"]
CONTAINERS = ["media", "uploads", "exports"]
QUEUES = ["export-requests"]


def account_url(service):
    return f"https://{settings.STORAGE_ACCOUNT_NAME}.{service}.core.windows.net"


def table_service():
    if settings.STORAGE_CONNECTION_STRING:
        return TableServiceClient.from_connection_string(settings.STORAGE_CONNECTION_STRING)
    return TableServiceClient(account_url("table"), credential=DefaultAzureCredential())


def blob_service():
    if settings.STORAGE_CONNECTION_STRING:
        return BlobServiceClient.from_connection_string(settings.STORAGE_CONNECTION_STRING)
    return BlobServiceClient(account_url("blob"), credential=DefaultAzureCredential())


def queue_service():
    if settings.STORAGE_CONNECTION_STRING:
        return QueueServiceClient.from_connection_string(settings.STORAGE_CONNECTION_STRING)
    return QueueServiceClient(account_url("queue"), credential=DefaultAzureCredential())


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
    """Create every table and container that does not exist yet."""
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


def delete_storage():
    for name in TABLES:
        table_service().delete_table(table_name(name))
    for name in CONTAINERS:
        blob_service().delete_container(container_name(name))
    for name in QUEUES:
        queue_service().delete_queue(container_name(name))
