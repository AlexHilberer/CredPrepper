"""Where the OAuth side of the MCP server keeps its records: registered apps, pending sign-ins,
one-time codes and hashed tokens, each with an expiry.
"""

import hashlib
import time

from azure.core.exceptions import ResourceNotFoundError

from exams.store.clients import table
from exams.store.documents import decode, encode

CLIENTS, STATES, CODES, TOKENS = "mcpclients", "mcpstates", "mcpcodes", "mcptokens"
PARTITION = "p"


def digest(secret):
    """What is stored instead of a token or code, so a leaked table gives nobody a way in."""
    return hashlib.sha256(secret.encode()).hexdigest()


def put(table_key, row, document, lifetime=None, **columns):
    document = {**document, "expires_at": time.time() + lifetime if lifetime else None}
    table(table_key).upsert_entity(encode(PARTITION, row, document, columns), mode="replace")


def fetch(table_key, row):
    """The record, or None when it is missing or expired (an expired one is removed)."""
    try:
        document = decode(table(table_key).get_entity(PARTITION, row))
    except ResourceNotFoundError:
        return None
    if document.get("expires_at") and document["expires_at"] < time.time():
        drop(table_key, row)
        return None
    return document


def drop(table_key, row):
    try:
        table(table_key).delete_entity(PARTITION, row)
    except ResourceNotFoundError:
        pass


def take(table_key, row):
    """The record, removed at the same time: for things that may be used once."""
    document = fetch(table_key, row)
    if document is not None:
        drop(table_key, row)
    return document


def count(table_key):
    return sum(
        1 for _ in table(table_key).query_entities("PartitionKey eq @p", parameters={"p": PARTITION}, select=["RowKey"])
    )


def rows_of(table_key, user, kind=None, client=None):
    """A user's records, optionally only of one kind or one client."""
    conditions, parameters = ["user eq @user"], {"user": user}
    for name, value in (("kind", kind), ("client", client)):
        if value is not None:
            conditions.append(f"{name} eq @{name}")
            parameters[name] = value
    return [
        decode(row) | {"row": row["RowKey"]}
        for row in table(table_key).query_entities(" and ".join(conditions), parameters=parameters)
    ]
