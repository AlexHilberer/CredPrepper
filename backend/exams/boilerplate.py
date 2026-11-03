"""Removes exam-practice boilerplate and known case study text from question stems by word overlap (Jaccard), ignoring case, punctuation and line breaks."""
import re
from pathlib import Path

from config.system_config import setting

SENTENCE_OVERLAP = setting("boilerplate", "sentence_overlap")
PARAGRAPH_OVERLAP = setting("boilerplate", "paragraph_overlap")
MIN_SENTENCE_WORDS = setting("boilerplate", "min_sentence_words")
MIN_PARAGRAPH_CHARS = setting("boilerplate", "min_paragraph_chars")
PANEL_JACCARD = setting("boilerplate", "panel_jaccard")
PANEL_CONTAINMENT = setting("boilerplate", "panel_containment")
PANEL_MIN_WORDS = setting("boilerplate", "panel_min_words")

PARAGRAPHS = re.compile(r"\n\s*\n")
SENTENCES = re.compile(r"(?<=[.!?])\s+")
STRUCTURED = re.compile(r"```|^\s*\|", re.M)
WORDS = re.compile(r"[a-z0-9]+")

# Text that sits in front of scenario based questions and case studies in exam practice material.
KNOWN_TEXT = (Path(__file__).parent / "data" / "exam_practice_boilerplate.txt").read_text(encoding="utf-8")


def words(text):
    """The lowercase alphanumeric words of a text as a set: case, punctuation and spacing do not matter."""
    return set(WORDS.findall(text.lower()))


def overlap(first, second):
    return len(first & second) / len(first | second) if first and second else 0.0


def same_text(first, second, jaccard=PANEL_JACCARD, containment=PANEL_CONTAINMENT, min_words=PANEL_MIN_WORDS):
    """Whether two word sets are the same text: close by Jaccard, or the smaller one almost entirely inside the other (a scenario with its tables written out against one that shows them as pictures). Short texts only count by Jaccard."""
    if overlap(first, second) >= jaccard:
        return True
    smaller = min(len(first), len(second))
    return smaller >= min_words and len(first & second) / smaller >= containment


def sentences_of(text):
    return [sentence for sentence in SENTENCES.split(" ".join(text.split())) if sentence]


KNOWN_SENTENCES = [words(sentence) for sentence in sentences_of(KNOWN_TEXT)]


def is_known_sentence(sentence):
    tokens = words(sentence)
    return len(tokens) >= MIN_SENTENCE_WORDS and any(overlap(tokens, known) >= SENTENCE_OVERLAP for known in KNOWN_SENTENCES)


def strip_boilerplate(text):
    """`text` without the known exam-practice sentences; other text, code and tables stay as they were."""
    if not isinstance(text, str) or len(text) < MIN_PARAGRAPH_CHARS:
        return text
    kept, changed = [], False
    for paragraph in PARAGRAPHS.split(text):
        if STRUCTURED.search(paragraph):
            kept.append(paragraph)
            continue
        sentences = sentences_of(paragraph)
        remaining = [sentence for sentence in sentences if not is_known_sentence(sentence)]
        if len(remaining) == len(sentences):
            kept.append(paragraph)
            continue
        changed = True
        if remaining:
            kept.append(" ".join(remaining))
    return "\n\n".join(kept).strip() if changed else text


def plain(text):
    """Text of a case study stored as HTML or Markdown, without the tags."""
    return re.sub(r"<[^>]+>", " ", text or "")


def paragraphs_of(text):
    """The paragraphs of a case study long enough to compare, as plain text."""
    return [" ".join(part.split()) for part in PARAGRAPHS.split(plain(text)) if len(" ".join(part.split())) >= MIN_PARAGRAPH_CHARS]


def known_paragraphs(texts):
    """[word set] of the paragraphs of known case studies, to compare questions with."""
    return [words(paragraph) for text in texts for paragraph in paragraphs_of(text)]


def drop_known(text, known, keep_last=0):
    """`text` without the paragraphs that are near copies of a known case study paragraph (`known_paragraphs`); the last `keep_last` paragraphs always stay."""
    if not known or not isinstance(text, str):
        return text
    parts = PARAGRAPHS.split(text)
    protected = len(parts) - keep_last
    kept = []
    for position, paragraph in enumerate(parts):
        tokens = words(paragraph)
        if position < protected and len(paragraph.strip()) >= MIN_PARAGRAPH_CHARS and any(overlap(tokens, other) >= PARAGRAPH_OVERLAP for other in known):
            continue
        kept.append(paragraph)
    return "\n\n".join(kept).strip()
