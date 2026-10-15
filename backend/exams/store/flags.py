from azure.core.exceptions import ResourceNotFoundError

from .clients import table
from .documents import decode, encode
from .records import Flag

FLAGS = "flags"
STATUS_OPEN = "open"


def row_key(number, flag_id):
    return f"{number:06d}|{flag_id}"


def public_id(flag):
    return f"{flag.number}.{flag.id}"


def split_id(public):
    number, _, flag_id = public.partition(".")
    return (int(number), flag_id) if number.isdigit() and flag_id else None


def save_flag(flag):
    columns = {"user": flag.user, "status": flag.status, "kind": flag.kind, "number": flag.number, "created_at": flag.created_at}
    table(FLAGS).upsert_entity(encode(flag.exam, row_key(flag.number, flag.id), flag.to_dict(), columns), mode="replace")


def get_flag(exam_slug, public):
    parts = split_id(public)
    if parts is None:
        return None
    try:
        return Flag.from_dict(decode(table(FLAGS).get_entity(exam_slug, row_key(*parts))))
    except ResourceNotFoundError:
        return None


def query(where, parameters):
    return sorted((Flag.from_dict(decode(row)) for row in table(FLAGS).query_entities(where, parameters=parameters)), key=lambda flag: flag.created_at, reverse=True)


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
