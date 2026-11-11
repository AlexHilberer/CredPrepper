from azure.core.exceptions import ResourceNotFoundError

from exams.core.inputs import parse_int
from exams.store.clients import table
from exams.store.concurrency import modify_record
from exams.store.documents import decode, encode
from exams.store.records import Flag
from exams.store.tables import delete_partition

FLAGS = "flags"
STATUS_OPEN = "open"


def row_key(number, flag_id):
    return f"{number:06d}|{flag_id}"


def public_id(flag):
    return f"{flag.number}.{flag.id}"


def split_id(public):
    number, _, flag_id = public.partition(".")
    number = parse_int(number)
    return (number, flag_id) if number is not None and flag_id else None


def columns_of(flag):
    return {
        "user": flag.user,
        "status": flag.status,
        "kind": flag.kind,
        "number": flag.number,
        "created_at": flag.created_at,
    }


def save_flag(flag):
    table(FLAGS).upsert_entity(
        encode(flag.exam, row_key(flag.number, flag.id), flag.to_dict(), columns_of(flag)), mode="replace"
    )


def update_flag(flag, change):
    """Change the stored flag in place (`change(flag)`, which may raise to refuse); safe against concurrent changes."""
    return modify_record(table(FLAGS), flag.exam, row_key(flag.number, flag.id), Flag, change, columns=columns_of)


def get_flag(exam_slug, public):
    parts = split_id(public)
    if parts is None:
        return None
    try:
        return Flag.from_dict(decode(table(FLAGS).get_entity(exam_slug, row_key(*parts))))
    except ResourceNotFoundError:
        return None


def query(where, parameters):
    return sorted(
        (Flag.from_dict(decode(row)) for row in table(FLAGS).query_entities(where, parameters=parameters)),
        key=lambda flag: flag.created_at,
        reverse=True,
    )


def all_rows():
    """Every flag of every exam, newest first."""
    return query("PartitionKey ne ''", {})


def list_for_user(user_id, exam_slug=None):
    """The user's own flags, newest first."""
    if exam_slug:
        return query("PartitionKey eq @exam and user eq @user", {"exam": exam_slug, "user": user_id})
    return query("user eq @user", {"user": user_id})


def list_open(exam_slug, number=None):
    flags = query("PartitionKey eq @exam and status eq @status", {"exam": exam_slug, "status": STATUS_OPEN})
    return [flag for flag in flags if number is None or flag.number == number]


def delete_flag(flag):
    try:
        table(FLAGS).delete_entity(flag.exam, row_key(flag.number, flag.id))
    except ResourceNotFoundError:
        pass


def delete_for_question(exam_slug, number):
    for flag in query("PartitionKey eq @exam and number eq @number", {"exam": exam_slug, "number": number}):
        delete_flag(flag)


def delete_for_exam(exam_slug):
    delete_partition(FLAGS, exam_slug)
