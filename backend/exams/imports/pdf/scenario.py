"""Questions of a series repeat one scenario in front of their own part; the shared text becomes a
scenario panel, as in the bank.
"""

import re

from config.system_config import setting
from exams.core import boilerplate

MIN_SHARED_BLOCKS = setting("pdf", "scenario_min_shared_blocks")
MIN_SHARED_CHARS = setting("pdf", "scenario_min_shared_chars")
BLOCK_OVERLAP = setting("pdf", "scenario_block_overlap")
TITLE_WORDS = setting("pdf", "scenario_title_words")


def blocks_of(stem):
    """The stem as paragraphs, plain paragraphs further split into sentences; code and tables stay whole."""
    blocks = []
    for paragraph in boilerplate.PARAGRAPHS.split(stem):
        if not paragraph.strip():
            continue
        sentences = boilerplate.sentences_of(paragraph)
        if boilerplate.STRUCTURED.search(paragraph) or len(sentences) <= 1:
            blocks.append(paragraph.strip())
        else:
            blocks.extend(sentences)
    return blocks


def same_block(first, second):
    return (
        first.strip() == second.strip()
        or boilerplate.overlap(boilerplate.words(first), boilerplate.words(second)) >= BLOCK_OVERLAP
    )


def shared_blocks(first, second):
    count = 0
    while count < min(len(first), len(second)) and same_block(first[count], second[count]):
        count += 1
    return count


def title_of(text):
    words = re.sub(r"[#*_`>|\n]+", " ", text).split()[:TITLE_WORDS]
    return "Scenario: " + " ".join(words)


def unique_title(title, panels):
    """Scenarios often start with the same words; panels are linked by title, so a taken title gets a number."""
    taken = {panel["title"] for panel in panels}
    candidate, number = title, 1
    while candidate in taken:
        number += 1
        candidate = f"{title} ({number})"
    return candidate


def hoist_scenarios(questions, panels):
    """Moves the scenario that consecutive questions repeat into a new scenario panel (added to
    `panels`) and trims their stems; returns nothing.
    """
    blocks = [
        blocks_of(boilerplate.strip_boilerplate(question["stem"])) if question["panel"] is None else []
        for question in questions
    ]
    position = 0
    while position < len(questions):
        run, prefix = [position], len(blocks[position])
        while position + len(run) < len(questions) and blocks[position + len(run)]:
            shared = shared_blocks(blocks[position], blocks[position + len(run)])
            if shared < MIN_SHARED_BLOCKS:
                break
            run.append(position + len(run))
            prefix = min(prefix, shared)
        scenario = "\n\n".join(blocks[position][:prefix])
        # every question keeps at least one block of its own
        usable = (
            len(run) >= 2 and len(scenario) >= MIN_SHARED_CHARS and all(len(blocks[member]) > prefix for member in run)
        )
        if usable:
            title = unique_title(title_of(scenario), panels)
            panels.append(
                {
                    "kind": "panel",
                    "number": None,
                    "title": title,
                    "stem": scenario,
                    "question_type": "scenario",
                    "options": [],
                    "figures": [],
                    "issues": [],
                }
            )
            for member in run:
                questions[member]["stem"] = "\n\n".join(blocks[member][prefix:])
                questions[member]["panel"] = title
        position += len(run)
