"""Stems as they should be compared for duplicates: without exam boilerplate and without case study
background, which questions of the same case study all share.
"""

import logging

from exams.ai import embeddings
from exams.ai.budget import BudgetExhausted
from exams.ai.foundry import EmbeddingUnavailable, is_enabled
from exams.core import boilerplate

logger = logging.getLogger(__name__)

SEMANTIC = 0.88
MIN_CHARS = 80
KEEP_LAST = 2  # the last paragraphs of a stem are the question itself and are never dropped
MAX_KNOWN = 400


def background_vectors(case_study_texts):
    """(numpy matrix of unit vectors of the known case study paragraphs, or None)."""
    import numpy

    paragraphs = list(
        dict.fromkeys(paragraph for text in case_study_texts for paragraph in boilerplate.paragraphs_of(text))
    )[:MAX_KNOWN]
    if not paragraphs:
        return None
    return numpy.array(embeddings.unit_vectors([paragraph[:600] for paragraph in paragraphs]), dtype="float32")


def drop_paraphrases(stems, case_study_texts):
    """The stems without paragraphs that say what a known case study says, in other words (embeddings);
    unchanged when the model is unavailable.
    """
    import numpy

    split = [boilerplate.PARAGRAPHS.split(stem) for stem in stems]
    candidates = [
        (position, number, part)
        for position, parts in enumerate(split)
        for number, part in enumerate(parts[:-KEEP_LAST])
        if len(part.strip()) >= MIN_CHARS
    ]
    if not candidates:
        return stems
    try:
        known = background_vectors(case_study_texts)
        if known is None:
            return stems
        vectors = numpy.array(
            embeddings.unit_vectors([part.strip()[:600] for _, _, part in candidates]), dtype="float32"
        )
    except BudgetExhausted:
        raise
    except EmbeddingUnavailable as error:
        logger.warning("Case study paragraphs could not be compared by meaning: %r", error)
        return stems
    nearest = (vectors @ known.T).max(axis=1)
    dropped = {(position, number) for (position, number, _), score in zip(candidates, nearest) if score >= SEMANTIC}
    return [
        "\n\n".join(part for number, part in enumerate(parts) if (position, number) not in dropped).strip()
        for position, parts in enumerate(split)
    ]


def comparison_stems(stems, case_study_texts=()):
    """`stems` ready for comparison: known boilerplate and near copies of the case studies removed by
    text, paraphrases by meaning.
    """
    known = boilerplate.known_paragraphs(case_study_texts)
    cleaned = [boilerplate.drop_known(boilerplate.strip_boilerplate(stem), known, KEEP_LAST) for stem in stems]
    return drop_paraphrases(cleaned, case_study_texts) if known and is_enabled() else cleaned
