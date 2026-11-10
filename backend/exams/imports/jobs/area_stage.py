"""Shared area stage: a question that names no area gets the exam's area the model finds best."""

import logging

from exams.ai import llm
from exams.imports.pdf import areas as pdf_areas

logger = logging.getLogger(__name__)
NOTE = "Area suggested: {name}."


def has_area(raw):
    return isinstance(raw, dict) and any(
        isinstance(raw.get(key), str) and raw[key].strip() for key in ("area", "topic")
    )


def text_of(raw):
    for key in ("text", "stem", "stemRaw"):
        if isinstance(raw.get(key), str) and raw[key].strip():
            return raw[key]
    return "question"


def fill_missing(names, raws):
    """Set `area` of every question without one to the model's choice among `names`; returns {position:
    area name}. A model failure leaves the questions without an area (the review then asks for one).
    """
    wanted = [position for position, raw in enumerate(raws) if isinstance(raw, dict) and not has_area(raw)]
    if not wanted or not names:
        return {}
    try:
        chosen, _ = pdf_areas.classify(names, [text_of(raws[position]) for position in wanted])
    except llm.LlmError as error:
        logger.warning("Suggesting areas failed: %r", error)
        return {}
    found = {position: area for position, area in zip(wanted, chosen) if area}
    for position, area in found.items():
        raws[position]["area"] = area
    return found
