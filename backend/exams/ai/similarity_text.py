import hashlib
import re

from config.system_config import setting
from exams.core.boilerplate import strip_boilerplate
from exams.store.records import full_payload

MAX_CHARS = setting("similarity", "text_chars")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
HTML_TAG = re.compile(r"</?[A-Za-z][^>]*>")
URL = re.compile(r"(?:https?://|www\.)\S+")
NON_WORD = re.compile(r"[\W_]+")


def strings_of(value):
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def dicts_of(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def text_of(value):
    return value if isinstance(value, str) else ""


def clean(text):
    for pattern in (IMAGE, HTML_TAG, URL):
        text = pattern.sub(" ", text)
    return " ".join(NON_WORD.sub(" ", text).lower().split())


def similarity_parts(question_type, stem, answer_text, payload):
    """The raw pieces a question is compared by (the stem first), never the explanation or case study."""
    payload = full_payload(payload if isinstance(payload, dict) else {})
    blanks = dicts_of(payload["blanks"])
    return [
        strip_boilerplate(text_of(stem)),
        *sorted(text_of(item.get("text")) for item in dicts_of(payload["choices"])),
        *sorted(text_of(item.get("text")) for item in dicts_of(payload["statements"])),
        *(text_of(blank.get("label")) for blank in blanks),
        *sorted(option for blank in blanks for option in strings_of(blank.get("options"))),
        *sorted(strings_of(payload["items"])),
        *(text_of(slot.get("label")) for slot in dicts_of(payload["slots"])),
        text_of(payload["template"]),
        text_of(answer_text) if question_type == "answer_reveal" else "",
    ]


def similarity_text(question_type, stem, answer_text, payload):
    """The cleaned text two questions are compared by: stem and answers."""
    return clean("\n".join(similarity_parts(question_type, stem, answer_text, payload)))[:MAX_CHARS]


def stem_text(stem):
    """The cleaned question text alone, to match a draft whose answers are not written yet."""
    return clean(strip_boilerplate(text_of(stem)))[:MAX_CHARS]


def has_answers(question_type, stem, answer_text, payload):
    return any(clean(part) for part in similarity_parts(question_type, stem, answer_text, payload)[1:])


def text_hash(text, model):
    return hashlib.sha1(f"{model}\n{text}".encode()).hexdigest()
