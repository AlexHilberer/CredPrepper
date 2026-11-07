"""Sorts questions into the areas an uploader listed, by asking the model once per batch of questions."""

from config.system_config import setting
from exams.ai import llm
from exams.ai.prompt_text import prompt

BATCH = setting("pdf", "areas_batch")
SNIPPET = setting("pdf", "areas_snippet_chars")
SYSTEM = prompt("area_sort_system")


def schema(names):
    item = {
        "type": "object",
        "properties": {"index": {"type": "integer"}, "area": {"type": "string", "enum": names}},
        "required": ["index", "area"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"areas": {"type": "array", "items": item}},
        "required": ["areas"],
        "additionalProperties": False,
    }


def classify(names, texts):
    """([area name or None per text], Usage); raises llm.LlmError."""
    usage, chosen = llm.Usage(), []
    for start in range(0, len(texts), BATCH):
        group = texts[start : start + BATCH]
        listing = (
            "Areas:\n"
            + "\n".join(f"- {name}" for name in names)
            + "\n\nQuestions:\n"
            + "\n\n".join(f"[{index}] {text[:SNIPPET]}" for index, text in enumerate(group))
        )
        answer, used = llm.chat(SYSTEM, [llm.text_part(listing)], schema(names), effort="low", max_output=4000)
        usage.add(used)
        found = {entry["index"]: entry["area"] for entry in answer["areas"]}
        chosen += [found[index] if found.get(index) in names else None for index in range(len(group))]
    return chosen, usage
