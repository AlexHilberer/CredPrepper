"""Finds the case study or scenario an exam already has for text that was written slightly differently,
so an import reuses it instead of adding a near copy.
"""

from exams.core import boilerplate
from exams.store import panels


def known_panels(exam_slug):
    """[(panel, word set of its text)] of the exam's case studies and scenarios."""
    return [
        (panel, boilerplate.words(boilerplate.plain(panel.markdown or panel.html)))
        for panel in panels.list_panels(exam_slug)
    ]


def find(known, markdown):
    """The known panel whose text is the same as `markdown` (ignoring case, punctuation and small
    rewordings), else None.
    """
    words = boilerplate.words(boilerplate.plain(markdown or ""))
    return next((panel for panel, other in known if words and boilerplate.same_text(words, other)), None)
