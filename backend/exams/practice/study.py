"""What a person knows of the questions of an exam, shared by every study mode.

Each question has a Leitner box (0 never answered, 1 to 5) and, per mode, counts of good, partial and wrong
answers. Tags and the "difficult" mark sit next to them, so one record gives the scope of a study session.
"""

from rest_framework.exceptions import ValidationError

from config.system_config import setting

MODES = ("practice", "exam", "cards")
GOOD, PARTIAL, WRONG = 0, 1, 2
OUTCOMES = {"good": GOOD, "partial": PARTIAL, "wrong": WRONG}
TOP_BOX = 5
MEMORY = {"new": (0,), "poor": (1, 2), "medium": (3,), "good": (4, 5)}
MAX_TAGS_PER_EXAM = setting("study", "max_tags_per_exam")
MAX_TAGS_PER_QUESTION = setting("study", "max_tags_per_question")
MAX_TAG_LENGTH = setting("study", "max_tag_length")


def outcome_of(correct, total):
    if correct >= total:
        return GOOD
    return WRONG if correct <= 0 else PARTIAL


def box_after(box, outcome):
    """Right moves up one box, partly right stays, wrong goes back to box 1; a new question starts in box 1."""
    if outcome == GOOD:
        return min(max(box, 1) + 1, TOP_BOX)
    return max(box, 1) if outcome == PARTIAL else 1


def entry_of(study, number):
    return study.questions.setdefault(str(number), {"box": 0})


def undo_last(entry):
    """Take back the last recorded result of a question (the person corrects it right after checking)."""
    last = entry.pop("last", None)
    if last:
        mode, outcome, box = last
        counts = entry.get(mode)
        if counts and counts[outcome] > 0:
            counts[outcome] -= 1
        entry["box"] = box


def record(study, mode, number, outcome, replace_last=False):
    entry = entry_of(study, number)
    if replace_last:
        undo_last(entry)
    entry.setdefault(mode, [0, 0, 0])[outcome] += 1
    entry["last"] = [mode, outcome, entry["box"]]
    entry["box"] = box_after(entry["box"], outcome)


def delete_results(study, number=None, mode=None):
    """Forget the results of one question or all (of one mode, or of every mode and the box)."""
    keys = [str(number)] if number is not None else list(study.questions)
    for key in keys:
        entry = study.questions.get(key)
        if entry is None:
            continue
        if mode is None:
            del study.questions[key]
            continue
        entry.pop(mode, None)
        if entry.get("last") and entry["last"][0] == mode:
            del entry["last"]
        if not any(entry.get(name) for name in MODES):
            del study.questions[key]


def clean_tag(name):
    tag = " ".join(str(name).split())
    if not tag:
        raise ValidationError("A tag needs a name.")
    if len(tag) > MAX_TAG_LENGTH:
        raise ValidationError(f"A tag can have at most {MAX_TAG_LENGTH} characters.")
    return tag


def existing_spelling(study, tag):
    return next((name for name in study.tags if name.lower() == tag.lower()), tag)


def set_tags(study, number, tags, marked=None):
    """Replace the tags of one question (and set or clear its difficult mark when `marked` is given)."""
    wanted = []
    for name in tags:
        tag = existing_spelling(study, clean_tag(name))
        if tag.lower() not in [item.lower() for item in wanted]:
            wanted.append(tag)
    if len(wanted) > MAX_TAGS_PER_QUESTION:
        raise ValidationError(f"A question can have at most {MAX_TAGS_PER_QUESTION} tags.")
    for name in list(study.tags):
        numbers = [item for item in study.tags[name] if item != number]
        if numbers:
            study.tags[name] = numbers
        else:
            del study.tags[name]
    if len({*study.tags, *wanted}) > MAX_TAGS_PER_EXAM:
        raise ValidationError(f"An exam can have at most {MAX_TAGS_PER_EXAM} different tags.")
    for tag in wanted:
        study.tags[tag] = sorted({*study.tags.get(tag, []), number})
    if marked is not None:
        others = [item for item in study.marked if item != number]
        study.marked = sorted([*others, number] if marked else others)


def rename_tag(study, old, new):
    """Rename a tag; a name that exists already merges the two."""
    source = existing_spelling(study, clean_tag(old))
    if source not in study.tags:
        raise ValidationError("No such tag.")
    target = existing_spelling(study, clean_tag(new))
    numbers = study.tags.pop(source)
    study.tags[target] = sorted({*study.tags.get(target, []), *numbers})


def delete_tag(study, name):
    source = existing_spelling(study, clean_tag(name))
    if study.tags.pop(source, None) is None:
        raise ValidationError("No such tag.")


def memory_of(study, number):
    return study.questions.get(str(number), {}).get("box", 0)


def payload(study):
    stats = {key: {mode: entry[mode] for mode in MODES if entry.get(mode)} for key, entry in study.questions.items()}
    totals = {
        mode: [sum(entry.get(mode, [0, 0, 0])[index] for entry in study.questions.values()) for index in range(3)]
        for mode in MODES
    }
    return {
        "boxes": {key: entry["box"] for key, entry in study.questions.items()},
        "marked": study.marked,
        "tags": study.tags,
        "stats": {key: value for key, value in stats.items() if value},
        "totals": totals,
    }


def narrow(rows, study, tags=(), marked=False, memory=()):
    """The rows a study session may use: any of the tags, only marked ones, only the memory groups wanted."""
    wanted = {
        number
        for name in tags
        for tag, numbers in study.tags.items()
        if tag.lower() == name.lower()
        for number in numbers
    }
    boxes = {box for name in memory for box in MEMORY.get(name, ())}
    return [
        row
        for row in rows
        if (not tags or row["number"] in wanted)
        and (not marked or row["number"] in study.marked)
        and (not memory or memory_of(study, row["number"]) in boxes)
    ]
