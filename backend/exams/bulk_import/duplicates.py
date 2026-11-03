"""For each candidate, the closest questions already in the exam (no threshold: the reviewer judges)."""
import re

from .. import embeddings
from ..foundry import is_enabled
from ..similarity_text import similarity_text, stem_text
from ..store import embeddings as store, questions
from .. import boilerplate
from ..store.records import full_payload
from . import scenario

MATCHES = 3
ANSWER_OVERLAP = 0.8  # word overlap of the answer texts from which two questions count as the same
MIN_ANSWER_WORDS = 8  # short lists such as Yes/No say nothing


def matrix_of(stored, dimension, position):
    """Stored vectors as a numpy matrix (rows of another length, such as a missing stem vector, become zeros)."""
    import numpy

    zero = numpy.zeros(dimension, dtype=numpy.float32)
    return numpy.stack([numpy.frombuffer(vectors[position], dtype=numpy.float32) if len(vectors[position]) == dimension else zero for vectors in stored.values()])


LONG_STEM = 450
TAIL_PARAGRAPHS = 2


def tail_of(stem):
    """The last paragraphs of a long stem, cleaned: the question itself, without case study text the model copied in front of it; None for a stem that is short or has no more than that many paragraphs."""
    paragraphs = [part for part in re.split(r"\n\s*\n", stem) if stem_text(part) and not part.lstrip().upper().startswith("NOTE:")]
    if len(stem_text(stem)) <= LONG_STEM or len(paragraphs) <= TAIL_PARAGRAPHS:
        return None
    return stem_text("\n\n".join(paragraphs[-TAIL_PARAGRAPHS:])) or None


def answer_words(question_type, payload):
    """The words of what a learner picks from: choices, dropdown labels and options, statements, items, target labels and template; never the stem and never which answer is correct."""
    payload = full_payload(payload if isinstance(payload, dict) else {})
    texts = [choice.get("text") for choice in payload["choices"]] + [item.get("text") for item in payload["statements"]]
    for blank in payload["blanks"]:
        texts += [blank.get("label")] + list(blank.get("options") or [])
    texts += list(payload["items"]) + [slot.get("label") for slot in payload["slots"] if not str(slot.get("label") or "").lower().startswith("step")] + [payload["template"]]
    return boilerplate.words(" ".join(text for text in texts if isinstance(text, str)))


def answer_matches(exam_slug, drafts):
    """[{number: overlap}] per draft: bank questions of the same exam whose answer texts are (nearly) the same, whatever their stems say."""
    rows = questions.scan(exam_slug, retired="show")
    bank = {}
    for question in questions.fetch([(exam_slug, row["number"]) for row in rows]).values():
        words = answer_words(question.type, question.payload)
        if len(words) >= MIN_ANSWER_WORDS:
            bank[question.number] = words
    found = []
    for draft in drafts:
        words = answer_words(draft["type"], draft.get("payload"))
        found.append({number: round(boilerplate.overlap(words, other), 4) for number, other in bank.items() if len(words) >= MIN_ANSWER_WORDS and boilerplate.overlap(words, other) >= ANSWER_OVERLAP})
    return found


def draft_texts(draft):
    """(full text, stem text, tail of a long stem or None) of a draft, or None when the stem is too short to compare."""
    stem = stem_text(draft.get("stem") or "")
    if len(stem) < embeddings.MIN_QUERY_CHARS:
        return None
    return similarity_text(draft["type"], draft["stem"], draft.get("answer_text") or "", draft.get("payload") or {}), stem, tail_of(draft["stem"])


def vector_matches(exam_slug, texts, k):
    """[[{number, score}]] per draft by meaning: the best of full text, stem and the question's tail against the stored vectors."""
    results = [[] for _ in texts]
    todo = [index for index, parts in enumerate(texts) if parts]
    shown = {row["number"] for row in questions.scan(exam_slug, retired="show")}
    stored = {number: vectors for number, vectors in store.load_exam_vectors(exam_slug).items() if number in shown}
    if not stored:
        return results
    import numpy

    numbers = list(stored)
    matrices = None
    for start in range(0, len(todo), embeddings.BATCH):
        group = todo[start:start + embeddings.BATCH]
        flat, owners = [], []
        for index in group:
            for kind, text in zip(("full", "stem", "tail"), texts[index]):
                if text:
                    flat.append(text)
                    owners.append((index, kind))
        vectors = numpy.array(embeddings.unit_vectors(flat), dtype=numpy.float32)
        if matrices is None:
            matrices = matrix_of(stored, vectors.shape[1], 0), matrix_of(stored, vectors.shape[1], 1)
        best = {index: numpy.zeros(len(numbers), dtype=numpy.float32) for index in group}
        for vector, (index, kind) in zip(vectors, owners):
            against = matrices[0] if kind == "full" else matrices[1]
            best[index] = numpy.maximum(best[index], against @ vector)
        for index in group:
            order = numpy.argsort(-best[index])[:k]
            results[index] = [{"number": numbers[row], "score": round(float(best[index][row]), 4)} for row in order]
    return results


def merge(matches, same, k):
    """The meaning matches and the answer matches as one list, best first, each question with its higher score."""
    merged = {match["number"]: match["score"] for match in matches}
    for number, overlap in same.items():
        merged[number] = max(merged.get(number, 0.0), overlap)
    return [{"number": number, "score": score} for number, score in sorted(merged.items(), key=lambda pair: -pair[1])[:k]]


def closest(exam_slug, drafts, k=MATCHES, case_studies=()):
    """[[{number, score}]] parallel to `drafts`, best first; None when duplicate detection is off. `case_studies` are the texts of the known case studies, whose background is left out of the comparison. Raises EmbeddingUnavailable when Foundry fails."""
    if not is_enabled():
        return None
    stems = scenario.comparison_stems([draft.get("stem") or "" for draft in drafts], case_studies)
    results = vector_matches(exam_slug, [draft_texts({**draft, "stem": stem}) for draft, stem in zip(drafts, stems)], k)
    return [merge(matches, same, k) if same else matches for matches, same in zip(results, answer_matches(exam_slug, drafts))]
