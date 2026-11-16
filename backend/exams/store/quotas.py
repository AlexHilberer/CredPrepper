from exams.store.clients import table
from exams.store.concurrency import modify
from exams.store.tables import delete_rows

QUOTAS = "quotas"


def increment(owner, period, kind, limit):
    """Counts one use of `kind` by `owner` (a user id or a caller key) in `period` and returns the new count;
    when that would pass `limit` nothing is counted and `None` comes back.
    """
    refused = []

    def change(entity):
        if entity["count"] >= limit:
            refused.append(True)
            return entity
        return {**entity, "count": entity["count"] + 1}

    row = f"{period}:{kind}"
    stored = modify(
        table(QUOTAS), owner, row, change, create=lambda: {"PartitionKey": owner, "RowKey": row, "count": 0}
    )
    return None if refused else stored["count"]


def prune(owner, before_period):
    """Deletes the owner's rows of periods that sort before `before_period` (a `YYYY-MM-DD` day)."""
    keys = [
        row["RowKey"]
        for row in table(QUOTAS).query_entities(
            "PartitionKey eq @owner and RowKey lt @before",
            parameters={"owner": owner, "before": before_period},
            select=["RowKey"],
        )
    ]
    delete_rows(QUOTAS, owner, keys)
