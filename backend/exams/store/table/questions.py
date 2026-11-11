import json
import re

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError

from exams.core.errors import QuestionChanged
from exams.store.clients import table
from exams.store.documents import decode, encode
from exams.store.records import PANEL_KINDS, STATUS_UNVERIFIED, STATUS_VERIFIED, Question
from exams.store.tables import BATCH_SIZE, delete_rows

QUESTIONS = "questions"
UPLOAD_LINK = re.compile(r"/api/uploads/([^\s)\"'<>]+)")
BATCH_BYTES = 3_000_000
FETCH_SIZE = 40
LIGHT_COLUMNS = [
    "number",
    "status",
    "type",
    "area_id",
    "panel_id",
    "panel_kind",
    "accepted",
    "retired",
    "deleted_at",
    "deleted_by",
    "created_by",
    "created_at",
    "verified_by",
    "verified_at",
]


class QuestionNumberTaken(Exception):
    pass


def row_key(number):
    return f"{number:06d}"


def entity_of(question):
    columns = {name: getattr(question, name) for name in LIGHT_COLUMNS}
    return encode(question.exam, row_key(question.number), question.to_dict(), columns)


def create_question(question):
    try:
        result = table(QUESTIONS).create_entity(entity_of(question))
    except ResourceExistsError as error:
        raise QuestionNumberTaken(f"{question.exam} already has question {question.number}") from error
    question.version = result["etag"]


def save_question(question):
    """Write the question; one that was read from the table (it has a `version`) is only written if
    nobody saved it since, else QuestionChanged.
    """
    version = getattr(question, "version", "")
    if version:
        try:
            result = table(QUESTIONS).update_entity(
                entity_of(question), mode="replace", etag=version, match_condition=MatchConditions.IfNotModified
            )
        except ResourceModifiedError as error:
            raise QuestionChanged(f"{question.exam}.{question.number} was changed by someone else") from error
    else:
        result = table(QUESTIONS).upsert_entity(entity_of(question), mode="replace")
    question.version = result["etag"]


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
    keys = [
        row["RowKey"]
        for row in table(QUESTIONS).query_entities(
            "PartitionKey eq @exam", parameters={"exam": exam_slug}, select=["RowKey"]
        )
    ]
    keys = [key for key in keys if wanted is None or int(key) in wanted]
    delete_rows(QUESTIONS, exam_slug, keys)


RETIRED_MODES = ("hide", "show", "only")


def query_light(where, parameters, include_deleted, retired):
    rows = table(QUESTIONS).query_entities(
        where or "PartitionKey ne ''", parameters=parameters, select=["PartitionKey", *LIGHT_COLUMNS]
    )
    found = ({"exam": row["PartitionKey"], **{name: row.get(name) for name in LIGHT_COLUMNS}} for row in rows)
    shown = (row for row in found if include_deleted or not row["deleted_at"])
    if not include_deleted and retired != "show":
        shown = (row for row in shown if bool(row["retired"]) == (retired == "only"))
    return sorted(shown, key=lambda row: (row["exam"], row["number"]))


def scan(
    exam_slug=None,
    include_deleted=False,
    retired="hide",
    *,
    status=None,
    created_by_set=False,
    verified_at_set=False,
    deleted_only=False,
    area_unset_or_type=None,
):
    """Light rows (no content) of an exam or of every exam, ordered by exam and number; deleted ones
    only on request, retired ones only when `retired` is "show" or "only". The keywords narrow further:
    a `status`, a set created_by / verified_at, deleted rows only, or no area / the given type.
    """
    conditions, parameters = [], {}
    if exam_slug:
        conditions.append("PartitionKey eq @exam")
        parameters["exam"] = exam_slug
    if status is not None:
        conditions.append("status eq @status")
        parameters["status"] = status
    if created_by_set:
        conditions.append("created_by ne ''")
    if verified_at_set:
        conditions.append("verified_at ne ''")
    if deleted_only:
        conditions.append("deleted_at ne ''")
        include_deleted = True
    if area_unset_or_type is not None:
        conditions.append("( area_id eq 0 or type eq @type )")
        parameters["type"] = area_unset_or_type
    return query_light(" and ".join(conditions), parameters, include_deleted, retired)


def fetch(refs):
    found = {}
    refs = list(refs)
    for start in range(0, len(refs), FETCH_SIZE):
        group = refs[start : start + FETCH_SIZE]
        parameters = {}
        terms = []
        for index, (exam, number) in enumerate(group):
            parameters[f"e{index}"], parameters[f"r{index}"] = exam, row_key(number)
            terms.append(f"( PartitionKey eq @e{index} and RowKey eq @r{index} )")
        for entity in table(QUESTIONS).query_entities(" or ".join(terms), parameters=parameters):
            question = Question.from_dict(decode(entity))
            question.version = entity.metadata["etag"]
            found[(question.exam, question.number)] = question
    return found


def light_rows(exam_slug, numbers):
    """Light rows (deleted ones too) of just these questions of an exam, read without the documents."""
    numbers, found = sorted(set(numbers)), []
    for start in range(0, len(numbers), FETCH_SIZE):
        group = numbers[start : start + FETCH_SIZE]
        terms = " or ".join(f"RowKey eq @n{index}" for index in range(len(group)))
        found += query_light(
            f"PartitionKey eq @exam and ( {terms} )",
            {"exam": exam_slug, **{f"n{index}": row_key(number) for index, number in enumerate(group)}},
            True,
            "show",
        )
    return found


def get_question(exam_slug, number):
    try:
        entity = table(QUESTIONS).get_entity(exam_slug, row_key(number))
    except ResourceNotFoundError:
        return None
    question = Question.from_dict(decode(entity))
    question.version = entity.metadata["etag"]
    return question


def next_number(exam_slug):
    return max((row["number"] for row in scan(exam_slug, include_deleted=True)), default=0) + 1


def counts_of(rows):
    kinds = {kind: sum(row["panel_kind"] == kind for row in rows) for kind in PANEL_KINDS}
    return {
        "questions": len(rows),
        STATUS_VERIFIED: sum(row["status"] == STATUS_VERIFIED for row in rows),
        STATUS_UNVERIFIED: sum(row["status"] == STATUS_UNVERIFIED for row in rows),
        **kinds,
    }


def uploaded_images(question):
    """Blob names of the images users uploaded into a question's text (stem, answers, explanation, payload)."""
    return set(UPLOAD_LINK.findall(json.dumps(question.to_dict())))


def uploaded_images_of_exam(exam_slug, except_number=None):
    """Uploaded images used by the exam's questions (deleted ones too), optionally leaving one question out."""
    rows = [row for row in scan(exam_slug, include_deleted=True) if row["number"] != except_number]
    names = set()
    for question in fetch((exam_slug, row["number"]) for row in rows).values():
        names |= uploaded_images(question)
    return names
