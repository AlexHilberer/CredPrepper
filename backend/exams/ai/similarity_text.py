import hashlib

from config.system_config import setting
from exams.core.boilerplate import strip_boilerplate
from exams.store.question_text import clean, similarity_parts, text_of

MAX_CHARS = setting("similarity", "text_chars")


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
