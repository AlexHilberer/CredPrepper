from azure.core.exceptions import ResourceNotFoundError

from exams.store.clients import table
from exams.store.documents import decode

BATCH_SIZE = 100


def get_record(table_key, partition, row, record_class):
    try:
        return record_class.from_dict(decode(table(table_key).get_entity(partition, row)))
    except ResourceNotFoundError:
        return None


def list_records(table_key, partition, record_class):
    rows = table(table_key).query_entities("PartitionKey eq @partition", parameters={"partition": partition})
    return [record_class.from_dict(decode(row)) for row in rows]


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
