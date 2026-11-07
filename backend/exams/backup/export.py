"""Writes a backup: every table as a compressed file of JSON lines, the images once (shared by all
backups), and a manifest.
"""

import gzip
import json
import os
import tempfile

from config.system_config import setting
from exams.backup import layout
from exams.store import clients


def upload_json(target, name, data):
    target.upload_blob(name, json.dumps(data, ensure_ascii=False, indent=1).encode(), overwrite=True)


def write_table(target, stamp, name):
    """Uploads one table as `<stamp>/tables/<name>.jsonl.gz`; returns its row count and compressed size."""
    handle, path = tempfile.mkstemp(suffix=".jsonl.gz")
    os.close(handle)
    rows = 0
    try:
        with gzip.open(path, "wt", encoding="utf-8") as out:
            for entity in clients.table(name).query_entities("PartitionKey ne ''"):
                out.write(layout.entity_line(entity) + "\n")
                rows += 1
        size = os.path.getsize(path)
        with open(path, "rb") as source:
            target.upload_blob(f"{stamp}/tables/{name}.jsonl.gz", source, overwrite=True)
    finally:
        os.unlink(path)
    return {"rows": rows, "bytes": size}


def copy_images(target, container_name, say):
    """Copies the images of one container that the backup area does not hold yet (same name and size);
    returns [{name, size}] of all of them.
    """
    prefix = f"blobs/{container_name}/"
    held = {blob.name: blob.size for blob in target.list_blobs(name_starts_with=prefix)}
    source, listed, copied = clients.container(container_name), [], 0
    for blob in source.list_blobs():
        listed.append({"name": blob.name, "size": blob.size})
        if held.get(prefix + blob.name) != blob.size:
            target.upload_blob(prefix + blob.name, source.download_blob(blob.name).chunks(), overwrite=True)
            copied += 1
    say(f"  {container_name}: {len(listed)} files, {copied} copied")
    return listed


def prune(target, keep, say):
    """Removes the oldest backups beyond `keep` (their tables and manifests; the shared images stay)."""
    stamps = sorted(
        {blob.name.split("/", 1)[0] for blob in target.list_blobs() if layout.is_stamp(blob.name.split("/", 1)[0])}
    )
    for stamp in stamps[:-keep] if keep else []:
        for blob in list(target.list_blobs(name_starts_with=f"{stamp}/")):
            target.delete_blob(blob.name)
        say(f"  removed the old backup {stamp}")


def backup(target, keep=None, include_exports=False, say=print):
    """Writes a new backup into `target` (a container client) and returns its manifest."""
    keep = setting("backup", "keep") if keep is None else keep
    stamp = layout.new_stamp()
    say(f"Backup {stamp}")
    tables = {}
    for name in layout.tables_of(include_exports):
        tables[name] = write_table(target, stamp, name)
        say(f"  {name}: {tables[name]['rows']} rows")
    images = {name: copy_images(target, name, say) for name in layout.containers_of(include_exports)}
    manifest = {
        "format": layout.FORMAT,
        "stamp": stamp,
        "includes_exports": include_exports,
        "tables": tables,
        "images": images,
    }
    upload_json(target, f"{stamp}/manifest.json", manifest)
    upload_json(target, "latest.json", {"backup": stamp})
    prune(target, keep, say)
    say(f"Backup {stamp} is complete.")
    return manifest
