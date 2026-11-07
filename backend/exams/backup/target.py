"""The container a backup is written to or read from: in this storage account, or in another one (remote)."""

from azure.core.exceptions import HttpResponseError, ResourceExistsError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from django.conf import settings

from exams.store import clients

DEFAULT_CONTAINER = "backups"


def backup_container(account="", connection="", name=DEFAULT_CONTAINER):
    """The container client; `account` (managed identity) or `connection` (a connection string) name
    another storage account, else this one.
    """
    account = account or settings.BACKUP_STORAGE_ACCOUNT_NAME
    connection = connection or settings.BACKUP_STORAGE_CONNECTION_STRING
    if connection:
        container = BlobServiceClient.from_connection_string(connection).get_container_client(name)
    elif account:
        container = BlobServiceClient(
            f"https://{account}.blob.core.windows.net", credential=DefaultAzureCredential()
        ).get_container_client(name)
    else:
        container = clients.container(name)
    try:
        container.create_container()
    except ResourceExistsError:
        pass
    except HttpResponseError:
        pass  # the container may exist while this identity may not create containers
    return container
