"""For each candidate, the closest questions already in the exam (no threshold: the reviewer judges)."""
from operator import mul

from .. import embeddings
from ..foundry import is_enabled
from ..similarity_text import similarity_text, stem_text
from ..store import embeddings as store, questions

MATCHES = 3


def dot(first, second):
    return sum(map(mul, first, second)) if len(first) == len(second) else 0.0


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
    for start in range(0, len(todo), embeddings.BATCH):
        group = todo[start:start + embeddings.BATCH]
        vectors = embeddings.unit_vectors([texts[index][0] for index in group] + [texts[index][1] for index in group])
        for position, index in enumerate(group):
            full, stem = vectors[position], vectors[len(group) + position]
            scored = sorted(((max(dot(stem, stem_vector), dot(full, vector)), number) for number, (vector, stem_vector, _) in stored.items()), reverse=True)[:k]
            results[index] = [{"number": number, "score": round(score, 4)} for score, number in scored]
    return results
