"""For each candidate, the closest questions already in the exam (no threshold: the reviewer judges)."""
from .. import embeddings
from ..foundry import is_enabled
from ..similarity_text import similarity_text, stem_text
from ..store import embeddings as store, questions

MATCHES = 3


def matrix_of(stored, dimension, position):
    """Stored vectors as a numpy matrix (rows of another length, such as a missing stem vector, become zeros)."""
    import numpy

    zero = numpy.zeros(dimension, dtype=numpy.float32)
    return numpy.stack([numpy.frombuffer(vectors[position], dtype=numpy.float32) if len(vectors[position]) == dimension else zero for vectors in stored.values()])


def draft_texts(draft):
    """(full text, stem text) of a draft, or None when the stem is too short to compare."""
    stem = stem_text(draft.get("stem") or "")
    if len(stem) < embeddings.MIN_QUERY_CHARS:
        return None
    return similarity_text(draft["type"], draft["stem"], draft.get("answer_text") or "", draft.get("payload") or {}), stem


def closest(exam_slug, drafts, k=MATCHES):
    """[[{number, score}]] parallel to `drafts`, best first; None when duplicate detection is off. Raises EmbeddingUnavailable when Foundry fails."""
    if not is_enabled():
        return None
    texts = [draft_texts(draft) for draft in drafts]
    results = [[] for _ in drafts]
    todo = [index for index, pair in enumerate(texts) if pair]
    shown = {row["number"] for row in questions.scan(exam_slug, retired="show")}
    stored = {number: vectors for number, vectors in store.load_exam_vectors(exam_slug).items() if number in shown}
    if not stored:
        return results
    import numpy

    numbers = list(stored)
    matrices = None
    for start in range(0, len(todo), embeddings.BATCH):
        group = todo[start:start + embeddings.BATCH]
        vectors = numpy.array(embeddings.unit_vectors([texts[index][0] for index in group] + [texts[index][1] for index in group]), dtype=numpy.float32)
        if matrices is None:
            matrices = matrix_of(stored, vectors.shape[1], 0), matrix_of(stored, vectors.shape[1], 1)
        scores = numpy.maximum(vectors[:len(group)] @ matrices[0].T, vectors[len(group):] @ matrices[1].T)
        for position, index in enumerate(group):
            best = numpy.argsort(-scores[position])[:k]
            results[index] = [{"number": numbers[row], "score": round(float(scores[position][row]), 4)} for row in best]
    return results
