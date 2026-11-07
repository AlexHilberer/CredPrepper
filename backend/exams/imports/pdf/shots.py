"""Worked examples for the converter: real hotspots from our own cleanup, with their pictures and the
question we made of them.
"""

import json
import os
from functools import lru_cache

from exams.ai import llm

FOLDER = os.path.join(os.path.dirname(__file__), "shots")


@lru_cache(maxsize=1)
def library():
    """[(tags, parts, answer)] of every worked example; the images are read once."""
    with open(os.path.join(FOLDER, "shots.json"), encoding="utf-8") as handle:
        shots = json.load(handle)
    examples = []
    for shot in shots:
        parts = [llm.text_part("Extracted question:\n" + json.dumps(shot["question"], ensure_ascii=False))]
        for number, image in enumerate(shot["images"], 1):
            with open(os.path.join(FOLDER, image["file"]), "rb") as picture:
                parts += [llm.text_part(f"Image {number} role={image['role']}"), llm.image_part(picture.read())]
        examples.append((tuple(shot["tags"]), parts, shot["answer"]))
    return tuple(examples)


def worked_examples(kind=None):
    """[(parts, answer)] for llm.chat: every example, or for a question already known to be a dropdown,
    drag and drop or statements only those of that type plus the counter-examples.
    """
    return tuple(
        (parts, answer) for tags, parts, answer in library() if kind is None or kind in tags or "always" in tags
    )
