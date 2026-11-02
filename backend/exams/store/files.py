from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import ContentSettings

from .clients import container


def put(container_key, name, data, content_type):
    container(container_key).upload_blob(name, data, overwrite=True, content_settings=ContentSettings(content_type=content_type))


def get(container_key, name):
    """The blob's bytes, or None when it does not exist."""
    try:
        return container(container_key).download_blob(name).readall()
    except ResourceNotFoundError:
        return None


def size_of(container_key, name):
    try:
        return container(container_key).get_blob_client(name).get_blob_properties().size
    except ResourceNotFoundError:
        return None


def open_stream(container_key, name):
    """(chunks, content_type, size) for a blob, or None when it does not exist."""
    try:
        stream = container(container_key).download_blob(name)
    except ResourceNotFoundError:
        return None
    return stream.chunks(), stream.properties.content_settings.content_type, stream.size


def delete_prefix(container_key, prefix):
    for blob in list(container(container_key).list_blobs(name_starts_with=prefix)):
        delete(container_key, blob.name)


def delete(container_key, name):
    try:
        container(container_key).delete_blob(name)
    except ResourceNotFoundError:
        pass
