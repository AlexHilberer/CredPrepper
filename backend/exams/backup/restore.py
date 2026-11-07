"""Reads a backup into this system: every table, then the images; refuses a system that already holds
data unless told to overwrite.
"""

import gzip
import json
import os
import tempfile

from exams.backup import layout
from exams.store import clients

BATCH_ROWS = 100
BATCH_BYTES = 3_000_000


class RestoreRefused(Exception):
    pass


def read_json(source, name):
    return json.loads(source.download_blob(name).readall())


def chosen_backup(source, backup):
    stamp = read_json(source, "latest.json")["backup"] if backup == "latest" else backup
    if not layout.is_stamp(stamp):
        raise RestoreRefused(f"{stamp!r} is not the name of a backup (they look like 20261103T020000Z)")
    return stamp


def is_empty():
    return next(iter(clients.table("exams").query_entities("PartitionKey ne ''", select=["RowKey"])), None) is None


def restore_table(source, stamp, name):
    """Upserts every row of one table in transactions per partition; returns the row count."""
    handle, path = tempfile.mkstemp(suffix=".jsonl.gz")
    os.close(handle)
    table, rows, batch, size, partition = clients.table(name), 0, [], 0, None

    def flush():
        nonlocal batch, size
        if batch:
            table.submit_transaction(batch)
        batch, size = [], 0

    try:
        with open(path, "wb") as out:
            source.download_blob(f"{stamp}/tables/{name}.jsonl.gz").readinto(out)
        with gzip.open(path, "rt", encoding="utf-8") as lines:
            for line in lines:
                entity = layout.entity_of_line(line)
                if entity["PartitionKey"] != partition or len(batch) == BATCH_ROWS or size + len(line) > BATCH_BYTES:
                    flush()
                    partition = entity["PartitionKey"]
                batch.append(("upsert", entity, {"mode": "replace"}))
                size += len(line)
                rows += 1
            flush()
    finally:
        os.unlink(path)
    return rows


def restore_images(source, container_name, listed, say):
    """Copies the images of one container that this system does not hold yet (same name and size);
    returns how many were copied.
    """
    target = clients.container(container_name)
    held = {blob.name: blob.size for blob in target.list_blobs()}
    copied = 0
    for image in listed:
        if held.get(image["name"]) != image["size"]:
            target.upload_blob(
                image["name"], source.download_blob(f"blobs/{container_name}/{image['name']}").chunks(), overwrite=True
            )
            copied += 1
    say(f"  {container_name}: {len(listed)} files, {copied} copied")
    return copied


def restore(source, backup="latest", overwrite=False, say=print):
    """Restores `backup` (a name, or `latest`) from `source` (a container client) into this system and
    returns the manifest.
    """
    stamp = chosen_backup(source, backup)
    manifest = read_json(source, f"{stamp}/manifest.json")
    if manifest.get("format") != layout.FORMAT:
        raise RestoreRefused(f"Unknown backup format {manifest.get('format')!r}.")
    clients.create_storage()
    if not overwrite and not is_empty():
        raise RestoreRefused(
            "This system already holds data. Restore into a fresh one, or pass --overwrite to write the backup over it."
        )
    say(f"Restoring {stamp}")
    for name, info in manifest["tables"].items():
        rows = restore_table(source, stamp, name)
        say(f"  {name}: {rows} rows")
        if rows != info["rows"]:
            raise RestoreRefused(
                f"{name} holds {rows} rows in the backup file but its manifest says {info['rows']}; the backup is damaged."
            )
    for container_name, listed in manifest["images"].items():
        restore_images(source, container_name, listed, say)
    say(f"Restored {stamp}.")
    return manifest
