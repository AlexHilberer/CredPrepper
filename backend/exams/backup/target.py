"""The container a backup is written to or read from: in this storage account, or in another one (remote)."""

from azure.core.exceptions import HttpResponseError, ResourceExistsError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from django.conf import settings

from exams.store import clients

DEFAULT_CONTAINER = "backups"


def add_location_arguments(parser, role, verb):
    """The `--<role>-account` and `--container` options of the backup and restore commands."""
    parser.add_argument(
        f"--{role}-account",
        default="",
        help=f"storage account {verb} (managed identity); default BACKUP_STORAGE_ACCOUNT_NAME, else this account",
    )
    parser.add_argument("--container", default=DEFAULT_CONTAINER)


def backup_container(account="", connection="", name=DEFAULT_CONTAINER, create=True):
    """The container client; `account` (managed identity) or `connection` (a connection string) name
    another storage account, else this one; `create=False` (reads) never makes the container.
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
    if create:
        try:
            container.create_container()
        except ResourceExistsError:
            pass
        except HttpResponseError:
            pass  # the container may exist while this identity may not create containers
    return container
