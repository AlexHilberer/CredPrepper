from azure.core.exceptions import ResourceNotFoundError

from exams.store.clients import table
from exams.store.documents import decode, encode

BATCH_SIZE = 100
BATCH_BYTES = 3_000_000
FETCH_SIZE = 40


def number_key(number):
    return f"{number:06d}"


def get_record(table_key, partition, row, record_class):
    try:
        return record_class.from_dict(decode(table(table_key).get_entity(partition, row)))
    except ResourceNotFoundError:
        return None


def list_records(table_key, partition, record_class, where=None, parameters=None):
    """Records of one partition, optionally narrowed by a filter on the light columns."""
    where = "PartitionKey eq @partition" + (f" and {where}" if where else "")
    rows = table(table_key).query_entities(where, parameters={"partition": partition, **(parameters or {})})
    return [record_class.from_dict(decode(row)) for row in rows]


def save_record(table_key, partition, row, record, columns=None):
    table(table_key).upsert_entity(encode(partition, row, record.to_dict(), columns), mode="replace")


def upsert_batched(table_key, entities):
    """Upsert entities of one partition in transactions of at most 100 rows and about 3 MB."""
    client = table(table_key)
    batch, size = [], 0
    for entity in entities:
        entity_size = sum(len(value) for value in entity.values() if isinstance(value, str))
        if batch and (len(batch) == BATCH_SIZE or size + entity_size > BATCH_BYTES):
            client.submit_transaction(batch)
            batch, size = [], 0
        batch.append(("upsert", entity, {"mode": "replace"}))
        size += entity_size
    if batch:
        client.submit_transaction(batch)


def query_by_rows(table_key, partition, row_keys, select=None):
    """Entities of one partition with these row keys, fetched in OR-queries of FETCH_SIZE rows."""
    row_keys = list(row_keys)
    for start in range(0, len(row_keys), FETCH_SIZE):
        group = row_keys[start : start + FETCH_SIZE]
        parameters = {"partition": partition, **{f"r{index}": key for index, key in enumerate(group)}}
        wanted = " or ".join(f"RowKey eq @r{index}" for index in range(len(group)))
        yield from table(table_key).query_entities(
            f"PartitionKey eq @partition and ( {wanted} )", parameters=parameters, select=select
        )


def delete_partition(table_key, partition):
    client = table(table_key)
    keys = [
        row["RowKey"]
        for row in client.query_entities(
            "PartitionKey eq @partition", parameters={"partition": partition}, select=["RowKey"]
        )
    ]
    delete_rows(table_key, partition, keys)


def delete_rows(table_key, partition, keys):
    client = table(table_key)
    for start in range(0, len(keys), BATCH_SIZE):
        client.submit_transaction(
            [("delete", {"PartitionKey": partition, "RowKey": key}) for key in keys[start : start + BATCH_SIZE]]
        )


def delete_row(table_key, partition, row):
    try:
        table(table_key).delete_entity(partition, row)
    except ResourceNotFoundError:
        pass
