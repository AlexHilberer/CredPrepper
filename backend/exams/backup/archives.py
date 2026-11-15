"""Finding backup archives in the container: the listing is the only index."""

from azure.core.exceptions import ResourceNotFoundError

from exams.backup import layout

ARCHIVE_TIER_TEXT = "This backup is in the Archive tier and has to be rehydrated first."


def list_archives(container):
    """The blobs that are backup archives (with metadata), newest first; other blobs are ignored."""
    found = [
        blob
        for blob in container.list_blobs(name_starts_with="certprepper-", include=["metadata"])
        if layout.stamp_of(blob.name)
    ]
    return sorted(found, key=lambda blob: blob.name, reverse=True)


def archive_properties(container, stamp):
    """The properties of one archive, or None when it does not exist."""
    try:
        return container.get_blob_client(layout.archive_name(stamp)).get_blob_properties()
    except ResourceNotFoundError:
        return None


def is_archived(properties):
    return str(properties.blob_tier) == "Archive"
