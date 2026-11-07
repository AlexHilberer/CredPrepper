from array import array

from azure.core.exceptions import ResourceNotFoundError

from exams.store.clients import table
from exams.store.questions import row_key
from exams.store.records import now_iso
from exams.store.tables import delete_partition as delete_table_partition
from exams.store.tables import delete_row as delete_table_row

EMBEDDINGS = "embeddings"


def get_row(exam_slug, number):
    try:
        entity = table(EMBEDDINGS).get_entity(exam_slug, row_key(number), select=["text_hash", "model"])
    except ResourceNotFoundError:
        return None
    return {"text_hash": entity["text_hash"], "model": entity["model"]}


def save_row(exam_slug, number, vector, stem_vector, text_hash, model):
    table(EMBEDDINGS).upsert_entity(
        {
            "PartitionKey": exam_slug,
            "RowKey": row_key(number),
            "vec": array("f", vector).tobytes(),
            "stem_vec": array("f", stem_vector).tobytes(),
            "text_hash": text_hash,
            "model": model,
            "updated_at": now_iso(),
        },
        mode="replace",
    )


def unpack(data):
    vector = array("f")
    vector.frombytes(bytes(data or b""))
    return vector


def load_exam_vectors(exam_slug):
    """{question number: (vector, stem vector, text hash)} for one exam."""
    entities = table(EMBEDDINGS).query_entities(
        "PartitionKey eq @exam", parameters={"exam": exam_slug}, select=["RowKey", "vec", "stem_vec", "text_hash"]
    )
    return {
        int(entity["RowKey"]): (unpack(entity["vec"]), unpack(entity.get("stem_vec")), entity["text_hash"])
        for entity in entities
    }


def delete_row(exam_slug, number):
    delete_table_row(EMBEDDINGS, exam_slug, row_key(number))


def delete_partition(exam_slug):
    delete_table_partition(EMBEDDINGS, exam_slug)
