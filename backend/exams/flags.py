from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from uuid import uuid4

from rest_framework.exceptions import APIException, ValidationError

from .retirement import set_retired
from .store import flags as flag_store
from .store.records import Flag, now_iso

KINDS = {"retired": "The question is retired and no longer valid", "wrong_answer": "The answer is wrong"}
MIN_TEXT, MAX_TEXT, MAX_LINK = 10, 2000, 500
DAILY_LIMIT = 20
ACCEPTED, DENIED = "accepted", "denied"


class Conflict(APIException):
    status_code = 409
    default_detail = "This flag was already answered."


def clean_text(data, name, required=True, minimum=MIN_TEXT):
    value = data.get(name, "")
    if not isinstance(value, str):
        raise ValidationError({name: "Send text."})
    value = value.strip()
    if not value and not required:
        return ""
    if len(value) < minimum or len(value) > MAX_TEXT:
        raise ValidationError({name: f"Write between {minimum} and {MAX_TEXT} characters."})
    return value


def clean_link(data):
    link = data.get("link", "")
    if not isinstance(link, str):
        raise ValidationError({"link": "Send a web address."})
    link = link.strip()
    if link:
        parsed = urlparse(link)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or len(link) > MAX_LINK:
            raise ValidationError({"link": f"Send a http(s) address of at most {MAX_LINK} characters."})
    return link


def create_flag(question, user, data):
    kind = data.get("kind")
    if kind not in KINDS:
        raise ValidationError({"kind": f"Choose one of {list(KINDS)}."})
    reason, link = clean_text(data, "reason"), clean_link(data)
    if question.retired:
        raise ValidationError({"kind": "This question is already retired."})
    mine = flag_store.list_for_user(user.id)
    if any(flag.status == flag_store.STATUS_OPEN and flag.kind == kind and (flag.exam, flag.number) == (question.exam, question.number) for flag in mine):
        raise ValidationError({"kind": "You already have an open flag of this kind on this question."})
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    if sum(flag.created_at >= since for flag in mine) >= DAILY_LIMIT:
        raise ValidationError({"detail": f"You can send {DAILY_LIMIT} flags a day. Try again tomorrow."})
    flag = Flag(exam=question.exam, number=question.number, id=uuid4().hex[:12], kind=kind, reason=reason, link=link, user=user.id, username=user.username)
    flag_store.save_flag(flag)
    return flag


def resolve(flag, question, user, data):
    """Accept or deny a flag and every other open flag of the same kind on the question; accepting may retire the question."""
    if flag.status != flag_store.STATUS_OPEN:
        raise Conflict()
    decision = data.get("decision")
    if decision not in ("accept", "deny"):
        raise ValidationError({"decision": "Choose accept or deny."})
    note = clean_text(data, "note", required=decision == "deny")
    retire = data.get("retire", False)
    if type(retire) is not bool:
        raise ValidationError({"retire": "Must be true or false."})
    retire = retire and decision == "accept"
    if retire and not question.retired:
        set_retired(question, user, True, note or flag.reason)
    siblings = [item for item in flag_store.list_open(flag.exam, flag.number) if item.kind == flag.kind]
    if retire:
        siblings += [item for item in flag_store.list_open(flag.exam, flag.number) if item.kind == "retired" and item.kind != flag.kind]
    for item in siblings:
        item.status = ACCEPTED if decision == "accept" else DENIED
        item.resolved_by, item.resolved_at, item.note, item.retired_question = user.username, now_iso(), note, retire
        flag_store.save_flag(item)
    return flag_store.get_flag(flag.exam, flag_store.public_id(flag))


def open_groups(exam_slugs):
    """Open flags of the given exams grouped by (exam, question number, kind), oldest first."""
    groups = {}
    for slug in exam_slugs:
        for flag in sorted(flag_store.list_open(slug), key=lambda item: item.created_at):
            groups.setdefault((slug, flag.number, flag.kind), []).append(flag)
    return groups
