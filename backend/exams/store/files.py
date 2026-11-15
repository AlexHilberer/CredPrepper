import base64

from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.storage.blob import BlobBlock, ContentSettings

from exams.store.clients import container
from exams.store.tables import number_key


def put(container_key, name, data, content_type):
    container(container_key).upload_blob(
        name, data, overwrite=True, content_settings=ContentSettings(content_type=content_type)
    )


def block_id(index):
    return base64.b64encode(number_key(index).encode()).decode()


def stage_block(container_key, name, index, data):
    """Uploads one piece of a large blob; it becomes visible once `commit_blocks` lists it."""
    container(container_key).get_blob_client(name).stage_block(block_id(index), data)


def commit_blocks(container_key, name, count, content_type):
    """Joins pieces 0..count-1 into the blob; raises ValueError when a piece was never uploaded."""
    client = container(container_key).get_blob_client(name)
    try:
        client.commit_block_list(
            [BlobBlock(block_id=block_id(index)) for index in range(count)],
            content_settings=ContentSettings(content_type=content_type),
        )
    except HttpResponseError as error:
        raise ValueError("A piece of the file is missing.") from error


def put_file(container_key, name, path, content_type):
    """Uploads a local file without reading it into memory."""
    with open(path, "rb") as handle:
        container(container_key).upload_blob(
            name, handle, overwrite=True, content_settings=ContentSettings(content_type=content_type), max_concurrency=4
        )


def names(container_key, prefix):
    return [blob.name for blob in container(container_key).list_blobs(name_starts_with=prefix)]


def get(container_key, name):
    """The blob's bytes, or None when it does not exist."""
    try:
        return container(container_key).download_blob(name).readall()
    except ResourceNotFoundError:
        return None


def read_range(container_key, name, offset, length):
    return container(container_key).download_blob(name, offset=offset, length=length).readall()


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


def discard_upload(container_key, name):
    """Removes a blob and any pieces of it that were staged but never committed (an interrupted upload)."""
    client = container(container_key).get_blob_client(name)
    try:
        _, uncommitted = client.get_block_list("uncommitted")
    except ResourceNotFoundError:
        return
    if uncommitted:
        client.commit_block_list([BlobBlock(block_id=block.id) for block in uncommitted])
    delete(container_key, name)


def delete_prefix(container_key, prefix):
    for blob in list(container(container_key).list_blobs(name_starts_with=prefix)):
        delete(container_key, blob.name)


def delete(container_key, name):
    try:
        container(container_key).delete_blob(name)
    except ResourceNotFoundError:
        pass
