from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError

from .documents import decode, encode

ATTEMPTS = 5


class UpdateConflict(Exception):
    pass


def modify(table_client, partition, row, change, create=None):
    """Read an entity, let `change(entity)` return the entity to write, and store it only if nobody wrote in between (else read again).

    `create()` gives the entity to start from when the row does not exist yet; without it a missing row raises."""
    for _ in range(ATTEMPTS):
        try:
            stored = table_client.get_entity(partition, row)
        except ResourceNotFoundError:
            if create is None:
                raise
            stored = None
        updated = change(create() if stored is None else stored)
        try:
            if stored is None:
                table_client.create_entity(updated)
            else:
                table_client.update_entity(updated, mode="replace", etag=stored.metadata["etag"], match_condition=MatchConditions.IfNotModified)
        except (ResourceModifiedError, ResourceExistsError):
            continue
        return updated
    raise UpdateConflict(f"{partition}/{row} kept changing; gave up after {ATTEMPTS} attempts")


def modify_record(table_client, partition, row, record_class, change, create=None, columns=None):
    """`modify` for an entity holding one record document: `change(record)` edits it in place; `create()` gives a new record; `columns(record)` its light columns. Returns the stored record."""
    def entity_of(record):
        return encode(partition, row, record.to_dict(), columns(record) if columns else None)

    def apply(entity):
        record = record_class.from_dict(decode(entity))
        change(record)
        saved.append(record)
        return entity_of(record)

    saved = []
    modify(table_client, partition, row, apply, create and (lambda: entity_of(create())))
    return saved[-1]
