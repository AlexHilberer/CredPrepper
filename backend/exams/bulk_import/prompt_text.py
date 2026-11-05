"""The prompts of the PDF importer live as files in prompts/ so they can be read and changed without touching code."""

from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).with_name("prompts")


@lru_cache(maxsize=None)
def prompt(name):
    """The text of prompts/<name>.md without leading or trailing blank lines."""
    return (FOLDER / f"{name}.md").read_text(encoding="utf-8").strip("\n")
