from urllib.parse import urlparse
from uuid import uuid4

from rest_framework.exceptions import APIException, ValidationError

from exams.questions.retirement import set_retired
from exams.store import flags as flag_store
from exams.store import questions
from exams.store.records import Flag, now_iso

KINDS = {
    "retired": "The question is retired and no longer valid",
    "wrong_answer": "The answer is wrong",
    "other": "Something else is wrong",
}
MIN_TEXT, MAX_TEXT, MAX_LINK = 10, 2000, 500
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


def is_web_address(link):
    try:
        parsed = urlparse(link)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def clean_link(data):
    link = data.get("link", "")
    if not isinstance(link, str):
        raise ValidationError({"link": "Send a web address."})
    link = link.strip()
    if link:
        if not is_web_address(link) or len(link) > MAX_LINK:
            raise ValidationError({"link": f"Send a http(s) address of at most {MAX_LINK} characters."})
    return link


def create_flag(question, user, data):
    kind = data.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValidationError({"kind": f"Choose one of {list(KINDS)}."})
    reason, link = clean_text(data, "reason"), clean_link(data)
    if question.retired:
        raise ValidationError({"kind": "This question is already retired."})
    mine = flag_store.list_for_user(user.id)
    if any(
        flag.status == flag_store.STATUS_OPEN
        and flag.kind == kind
        and (flag.exam, flag.number) == (question.exam, question.number)
        for flag in mine
    ):
        raise ValidationError({"kind": "You already have an open flag of this kind on this question."})
    flag = Flag(
        exam=question.exam,
        number=question.number,
        id=uuid4().hex[:12],
        kind=kind,
        reason=reason,
        link=link,
        user=user.id,
        username=user.username,
    )
    flag_store.save_flag(flag)
    return flag


def reopen(flag):
    def change(stored):
        stored.status, stored.resolved_by, stored.resolved_at, stored.note, stored.retired_question = (
            flag_store.STATUS_OPEN,
            "",
            "",
            "",
            False,
        )

    flag_store.update_flag(flag, change)


def resolve(flag, question, user, data):
    """Accept or deny a flag and every other open flag of the same kind on the question; accepting may
    retire the question.
    """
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

    def settle(item):
        def change(stored):
            if stored.status != flag_store.STATUS_OPEN:
                raise Conflict()
            stored.status = ACCEPTED if decision == "accept" else DENIED
            stored.resolved_by, stored.resolved_at, stored.note, stored.retired_question = (
                user.username,
                now_iso(),
                note,
                retire,
            )

        return flag_store.update_flag(item, change)

    resolved = settle(flag)
    if retire and not question.retired:
        try:
            set_retired(question, user, True, note or flag.reason)
        except Exception:
            reopen(resolved)
            raise
    for item in flag_store.list_open(flag.exam, flag.number):
        if item.id != flag.id and (item.kind == flag.kind or (retire and item.kind == "retired")):
            try:
                settle(item)
            except Conflict:
                pass  # someone else answered it first
    return resolved


def live(flags, exams):
    """The flags whose exam (a dict by slug) and question are not deleted."""
    wanted = {
        slug: {flag.number for flag in flags if flag.exam == slug}
        for slug in {flag.exam for flag in flags}
        if slug in exams
    }
    present = {
        slug: {row["number"] for row in questions.light_rows(slug, numbers) if not row["deleted_at"]}
        for slug, numbers in wanted.items()
    }
    return [flag for flag in flags if flag.number in present.get(flag.exam, ())]


def open_groups(exams):
    """Open flags on the questions of the given exams (a dict by slug) grouped by (exam, question
    number, kind), oldest first.
    """
    groups = {}
    for slug in exams:
        for flag in sorted(live(flag_store.list_open(slug), exams), key=lambda item: item.created_at):
            groups.setdefault((slug, flag.number, flag.kind), []).append(flag)
    return groups
