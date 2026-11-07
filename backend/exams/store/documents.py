import json
import re

from exams.core.errors import DocumentTooLarge

CHUNK_CHARS = 30_000
MAX_CHARS = 480_000
CHUNK_PROPERTY = re.compile(r"d\d\d")


def encode(partition, row, document, columns=None):
    """Table entity holding `document` as JSON spread over string properties (each is limited to 32K characters)."""
    text = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_CHARS:
        raise DocumentTooLarge(f"{partition}/{row} is {len(text)} characters; the limit is {MAX_CHARS}")
    entity = {"PartitionKey": partition, "RowKey": row, **(columns or {})}
    for index in range(0, max(len(text), 1), CHUNK_CHARS):
        entity[f"d{index // CHUNK_CHARS:02d}"] = text[index : index + CHUNK_CHARS]
    return entity


def decode(entity):
    chunks = sorted(name for name in entity if CHUNK_PROPERTY.fullmatch(name))
    return json.loads("".join(entity[name] for name in chunks))
