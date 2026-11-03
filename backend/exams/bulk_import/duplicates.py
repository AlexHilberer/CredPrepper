"""For each candidate, the closest questions already in the exam (no threshold: the reviewer judges)."""
import re

from .. import embeddings
from ..foundry import is_enabled
from ..similarity_text import similarity_text, stem_text
from ..store import embeddings as store, questions
from . import scenario

MATCHES = 3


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


def draft_texts(draft):
    """(full text, stem text, tail of a long stem or None) of a draft, or None when the stem is too short to compare."""
    stem = stem_text(draft.get("stem") or "")
    if len(stem) < embeddings.MIN_QUERY_CHARS:
        return None
    return similarity_text(draft["type"], draft["stem"], draft.get("answer_text") or "", draft.get("payload") or {}), stem, tail_of(draft["stem"])


def closest(exam_slug, drafts, k=MATCHES, case_studies=()):
    """[[{number, score}]] parallel to `drafts`, best first; None when duplicate detection is off. `case_studies` are the texts of the known case studies, whose background is left out of the comparison. Raises EmbeddingUnavailable when Foundry fails."""
    if not is_enabled():
        return None
    stems = scenario.comparison_stems([draft.get("stem") or "" for draft in drafts], case_studies)
    texts = [draft_texts({**draft, "stem": stem}) for draft, stem in zip(drafts, stems)]
    results = [[] for _ in drafts]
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
