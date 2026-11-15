"""The text of a case study or scenario and its word set, for a stored panel or a panel dict of a file."""

from exams.core import boilerplate


def panel_text(panel):
    """The markdown of a panel, else its html; empty for none."""
    if panel is None:
        return ""
    get = panel.get if isinstance(panel, dict) else lambda key: getattr(panel, key, None)
    return get("markdown") or get("html") or ""


def words_of(text):
    return boilerplate.words(boilerplate.plain(text or ""))


def panel_words(panel):
    return words_of(panel_text(panel))
