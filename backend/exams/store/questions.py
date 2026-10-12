from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError

from .clients import table
from .documents import decode, encode
from .records import PANEL_KINDS, STATUS_UNVERIFIED, STATUS_VERIFIED, Question

QUESTIONS = "questions"
BATCH_SIZE = 100
BATCH_BYTES = 3_000_000
FETCH_SIZE = 40
LIGHT_COLUMNS = ["number", "status", "type", "area_id", "panel_id", "panel_kind", "accepted", "created_by", "created_at", "verified_by", "verified_at"]


class QuestionNumberTaken(Exception):
    pass


def row_key(number):
    return f"{number:06d}"


def entity_of(question):
    columns = {name: getattr(question, name) for name in LIGHT_COLUMNS}
    return encode(question.exam, row_key(question.number), question.to_dict(), columns)


def create_question(question):
    try:
        table(QUESTIONS).create_entity(entity_of(question))
    except ResourceExistsError as error:
        raise QuestionNumberTaken(f"{question.exam} already has question {question.number}") from error


def save_question(question):
    table(QUESTIONS).upsert_entity(entity_of(question), mode="replace")


def save_questions(questions):
    """Upsert many questions of one exam, in transactions of at most 100 rows and about 3 MB."""
    batch, size = [], 0
    for question in questions:
        entity = entity_of(question)
        entity_size = sum(len(value) for value in entity.values() if isinstance(value, str))
        if batch and (len(batch) == BATCH_SIZE or size + entity_size > BATCH_BYTES):
            table(QUESTIONS).submit_transaction(batch)
            batch, size = [], 0
        batch.append(("upsert", entity, {"mode": "replace"}))
        size += entity_size
    if batch:
        table(QUESTIONS).submit_transaction(batch)


def delete_question(exam_slug, number):
    try:
        table(QUESTIONS).delete_entity(exam_slug, row_key(number))
    except ResourceNotFoundError:
        pass


def delete_questions(exam_slug, numbers=None):
    wanted = None if numbers is None else set(numbers)
    keys = [row["RowKey"] for row in table(QUESTIONS).query_entities("PartitionKey eq @exam", parameters={"exam": exam_slug}, select=["RowKey"])]
    keys = [key for key in keys if wanted is None or int(key) in wanted]
    for start in range(0, len(keys), BATCH_SIZE):
        table(QUESTIONS).submit_transaction([("delete", {"PartitionKey": exam_slug, "RowKey": key}) for key in keys[start:start + BATCH_SIZE]])


def scan(exam_slug=None, where="", parameters=None):
    """Light rows (status, type, area, ... but no content) of an exam, or of every exam, ordered by exam and number."""
    conditions = ["PartitionKey eq @exam"] if exam_slug else []
    conditions += [where] if where else []
    rows = table(QUESTIONS).query_entities(" and ".join(conditions) or "PartitionKey ne ''", parameters={"exam": exam_slug, **(parameters or {})}, select=["PartitionKey", *LIGHT_COLUMNS])
    return sorted(({"exam": row["PartitionKey"], **{name: row.get(name) for name in LIGHT_COLUMNS}} for row in rows), key=lambda row: (row["exam"], row["number"]))


def fetch(refs):
    """Full questions for (exam, number) pairs, keyed by those pairs."""
    found = {}
    refs = list(refs)
    for start in range(0, len(refs), FETCH_SIZE):
        group = refs[start:start + FETCH_SIZE]
        parameters = {}
        terms = []
        for index, (exam, number) in enumerate(group):
            parameters[f"e{index}"], parameters[f"r{index}"] = exam, row_key(number)
            terms.append(f"( PartitionKey eq @e{index} and RowKey eq @r{index} )")
        for entity in table(QUESTIONS).query_entities(" or ".join(terms), parameters=parameters):
            question = Question.from_dict(decode(entity))
            found[(question.exam, question.number)] = question
    return found


def get_question(exam_slug, number):
    try:
        return Question.from_dict(decode(table(QUESTIONS).get_entity(exam_slug, row_key(number))))
    except ResourceNotFoundError:
        return None


def next_number(exam_slug):
    return max((row["number"] for row in scan(exam_slug)), default=0) + 1


def counts_of(rows):
    kinds = {kind: sum(row["panel_kind"] == kind for row in rows) for kind in PANEL_KINDS}
    return {"questions": len(rows), STATUS_VERIFIED: sum(row["status"] == STATUS_VERIFIED for row in rows), STATUS_UNVERIFIED: sum(row["status"] == STATUS_UNVERIFIED for row in rows), **kinds}
