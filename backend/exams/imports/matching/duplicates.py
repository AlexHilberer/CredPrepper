"""For each candidate, the closest questions already in the exam (no threshold: the reviewer judges)."""

import re

from django.conf import settings

from config.system_config import setting
from exams.ai import embeddings
from exams.ai.foundry import is_enabled
from exams.ai.similarity_text import similarity_text, stem_text
from exams.core import boilerplate
from exams.imports.matching import scenario
from exams.store import embeddings as store
from exams.store import panels as panel_store
from exams.store import questions
from exams.store.records import full_payload

MATCHES = setting("duplicates", "matches")
ANSWER_OVERLAP = setting(
    "duplicates", "answer_overlap"
)  # word overlap of the answer texts from which two questions count as the same
MIN_ANSWER_WORDS = setting("duplicates", "min_answer_words")  # short lists such as Yes/No say nothing
SAME_ANSWERS = setting(
    "duplicates", "same_answers_score"
)  # the score of two questions that have the same set of correct answers
MIN_CORRECT = setting(
    "duplicates", "min_correct_answers"
)  # at least this many correct answers, with at least this many words, for that to mean anything
MIN_CORRECT_WORDS = setting("duplicates", "min_correct_words")


def matrix_of(stored, dimension, position):
    """Stored vectors as a numpy matrix (rows of another length, such as a missing stem vector, become zeros)."""
    import numpy

    zero = numpy.zeros(dimension, dtype=numpy.float32)
    return numpy.stack(
        [
            numpy.frombuffer(vectors[position], dtype=numpy.float32) if len(vectors[position]) == dimension else zero
            for vectors in stored.values()
        ]
    )


LONG_STEM = setting("duplicates", "long_stem_chars")
TAIL_PARAGRAPHS = setting("duplicates", "tail_paragraphs")


def tail_of(stem):
    """The last paragraphs of a long stem, cleaned: the question itself, without case study text the
    model copied in front of it; None for a stem that is short or has no more than that many
    paragraphs.
    """
    paragraphs = [
        part for part in re.split(r"\n\s*\n", stem) if stem_text(part) and not part.lstrip().upper().startswith("NOTE:")
    ]
    if len(stem_text(stem)) <= LONG_STEM or len(paragraphs) <= TAIL_PARAGRAPHS:
        return None
    return stem_text("\n\n".join(paragraphs[-TAIL_PARAGRAPHS:])) or None


def answer_words(payload):
    """The words of what a learner picks from: choices, dropdown labels and options, statements, items,
    target labels and template; never the stem and never which answer is correct.
    """
    payload = full_payload(payload if isinstance(payload, dict) else {})
    texts = [choice.get("text") for choice in payload["choices"]] + [item.get("text") for item in payload["statements"]]
    for blank in payload["blanks"]:
        texts += [blank.get("label")] + list(blank.get("options") or [])
    texts += (
        list(payload["items"])
        + [
            slot.get("label")
            for slot in payload["slots"]
            if not str(slot.get("label") or "").lower().startswith("step")
        ]
        + [payload["template"]]
    )
    return boilerplate.words(" ".join(text for text in texts if isinstance(text, str)))


def correct_answers(question_type, payload):
    """The correct answers of a dropdown, matching or ordering question as a set of normalized texts,
    or None when they say too little.
    """
    payload = full_payload(payload if isinstance(payload, dict) else {})
    if question_type == "dropdown":
        answers = [blank.get("answer") for blank in payload["blanks"]]
    elif question_type == "drag_drop":
        answers = [slot.get("answer") for slot in payload["slots"]]
    else:
        return None
    found = {" ".join(answer.lower().split()) for answer in answers if isinstance(answer, str) and answer.strip()}
    return found if len(found) >= MIN_CORRECT and len(boilerplate.words(" ".join(found))) >= MIN_CORRECT_WORDS else None


def answer_matches(exam_slug, drafts):
    """[{number: score}] per draft: bank questions of the same exam that offer (nearly) the same answer
    texts, or have exactly the same correct answers, whatever their stems say.
    """
    rows = questions.scan(exam_slug, retired="show")
    bank = {}
    for question in questions.fetch([(exam_slug, row["number"]) for row in rows]).values():
        bank[question.number] = (answer_words(question.payload), correct_answers(question.type, question.payload))
    found = []
    for draft in drafts:
        words, correct = answer_words(draft.get("payload")), correct_answers(draft["type"], draft.get("payload"))
        scores = {}
        for number, (other, other_correct) in bank.items():
            if (
                len(words) >= MIN_ANSWER_WORDS
                and len(other) >= MIN_ANSWER_WORDS
                and boilerplate.overlap(words, other) >= ANSWER_OVERLAP
            ):
                scores[number] = round(boilerplate.overlap(words, other), 4)
            if correct and correct == other_correct:
                scores[number] = max(scores.get(number, 0.0), SAME_ANSWERS)
        found.append(scores)
    return found


def draft_texts(draft):
    """(full text, stem text, tail of a long stem or None) of a draft, or None when the stem is too short to compare."""
    stem = stem_text(draft.get("stem") or "")
    if len(stem) < embeddings.MIN_QUERY_CHARS:
        return None
    return (
        similarity_text(draft["type"], draft["stem"], draft.get("answer_text") or "", draft.get("payload") or {}),
        stem,
        tail_of(draft["stem"]),
    )


def vector_matches(exam_slug, texts, k, allowed=None):
    """[[{number, score}]] per draft by meaning: the best of full text, stem and the question's tail
    against the stored vectors; `allowed[i]` limits draft i to those question numbers.
    """
    allowed = allowed or [None] * len(texts)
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
        group = todo[start : start + embeddings.BATCH]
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
            if allowed[index] is not None:
                best[index] = best[index] * numpy.array(
                    [number in allowed[index] for number in numbers], dtype=numpy.float32
                )
            order = numpy.argsort(-best[index])[:k]
            results[index] = [
                {"number": numbers[row], "score": round(float(best[index][row]), 4)}
                for row in order
                if best[index][row] > 0
            ]
    return results


def queries_of(exam_slug, drafts, stems):
    """[(draft index, stem to compare, allowed question numbers or None)]; a draft in a panel is also
    compared with the questions of the same panel.
    """
    texts = [
        (draft.get("new_panel") or {}).get("markdown") or (draft.get("new_panel") or {}).get("html") or ""
        for draft in drafts
    ]
    if not any(texts):
        return [(index, stem, None) for index, stem in enumerate(stems)]
    known = [
        (panel.id, boilerplate.words(boilerplate.plain(panel.markdown or panel.html)))
        for panel in panel_store.list_panels(exam_slug)
    ]
    by_panel = {}
    for row in questions.scan(exam_slug, retired="show"):
        by_panel.setdefault(row["panel_id"] or "", set()).add(row["number"])
    queries = []
    for index, (text, stem) in enumerate(zip(texts, stems)):
        if not text:
            queries.append((index, stem, None))
            continue
        words = boilerplate.words(boilerplate.plain(text))
        same = [panel_id for panel_id, other in known if boilerplate.same_text(words, other)]
        if same:
            queries.append((index, stem, set().union(*(by_panel.get(panel_id, set()) for panel_id in same))))
        queries.append((index, f"{text}\n\n{stem}", by_panel.get("", set())))
    return queries


def merge(matches, same, k):
    """The meaning matches and the answer matches as one list, best first, each question with its higher score."""
    merged = {match["number"]: match["score"] for match in matches}
    for number, overlap in same.items():
        merged[number] = max(merged.get(number, 0.0), overlap)
    return [
        {"number": number, "score": score} for number, score in sorted(merged.items(), key=lambda pair: -pair[1])[:k]
    ]


ROWS = setting(
    "duplicates", "file_rows"
)  # candidates compared per matrix product, which keeps memory flat for very large files


def within_file(drafts):
    """{position: (earlier position, score)} for drafts that repeat an earlier draft of the same upload.
    Two long stems must also repeat in their last paragraphs: questions of one case study share its text.
    """
    texts = [draft_texts(draft) if draft else None for draft in drafts]
    positions = [index for index, parts in enumerate(texts) if parts]
    if not is_enabled() or len(positions) < 2:
        return {}
    import numpy

    vectors = numpy.array(embeddings.unit_vectors([texts[index][0] for index in positions]), dtype=numpy.float32)
    long_ones = [row for row, index in enumerate(positions) if texts[index][2]]
    tails = dict(
        zip(long_ones, numpy.array(embeddings.unit_vectors([texts[positions[row]][2] for row in long_ones])))
        if long_ones
        else []
    )
    twins = {}
    for start in range(0, len(positions), ROWS):
        scores = vectors[start : start + ROWS] @ vectors.T
        for row, line in enumerate(scores):
            own = start + row
            earlier = line[:own]
            strong = numpy.nonzero(earlier >= settings.SIMILARITY_STRONG)[0]
            for best in strong[numpy.argsort(-earlier[strong])]:
                if own in tails and best in tails and float(tails[own] @ tails[best]) < settings.SIMILARITY_STRONG:
                    continue
                twins[positions[own]] = (positions[best], round(float(earlier[best]), 4))
                break
    return twins


def tail_checked(exam_slug, drafts, results):
    """Caps a strong match at the similarity of the question tails when both stems are long: questions of one
    case study share its text and differ only at the end.
    """
    pairs = []
    for index, matches in enumerate(results):
        own = tail_of((drafts[index] or {}).get("stem") or "")
        if own:
            pairs += [(index, match["number"], own) for match in matches if match["score"] >= settings.SIMILARITY_THRESHOLD]
    stored = questions.fetch([(exam_slug, number) for _, number, _ in pairs])
    checks = [
        (index, number, own, tail_of(stored[(exam_slug, number)].stem))
        for index, number, own in pairs
        if (exam_slug, number) in stored
    ]
    checks = [check for check in checks if check[3]]
    if not checks:
        return results
    vectors = embeddings.unit_vectors([text for check in checks for text in check[2:]])
    for position, (index, number, _, _) in enumerate(checks):
        similarity = sum(a * b for a, b in zip(vectors[2 * position], vectors[2 * position + 1]))
        for match in results[index]:
            if match["number"] == number:
                match["score"] = round(min(match["score"], similarity), 4)
    return [sorted(matches, key=lambda match: -match["score"]) for matches in results]


def closest(exam_slug, drafts, k=MATCHES, case_studies=()):
    """[[{number, score}]] parallel to `drafts`, best first; None when duplicate detection is off."""
    if not is_enabled():
        return None
    stems = scenario.comparison_stems([draft.get("stem") or "" for draft in drafts], case_studies)
    queries = queries_of(exam_slug, drafts, stems)
    found = vector_matches(
        exam_slug,
        [draft_texts({**drafts[index], "stem": stem}) for index, stem, _ in queries],
        k,
        [allowed for _, _, allowed in queries],
    )
    results = [[] for _ in drafts]
    for (index, _, _), matches in zip(queries, found):
        results[index] = merge(results[index], {match["number"]: match["score"] for match in matches}, k)
    return tail_checked(
        exam_slug,
        drafts,
        [
            merge(matches, same, k) if same else matches
            for matches, same in zip(results, answer_matches(exam_slug, drafts))
        ],
    )
