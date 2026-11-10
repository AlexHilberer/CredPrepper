"""Last import stage: a question discarded as incomplete may only lack its case study or scenario; try the ones of the file and the exam."""

import logging
from types import SimpleNamespace

from config.system_config import setting
from exams.ai import llm
from exams.ai.prompt_text import prompt
from exams.imports.jobs import completeness
from exams.store import panels as panel_store

logger = logging.getLogger(__name__)
SNIPPET = setting("imports", "rescue_panel_chars")
SYSTEM = prompt("panel_rescue_system")
NOTE = "Placed with the {kind} “{title}” so that it can be answered."


def schema(count):
    return {
        "type": "object",
        "properties": {
            "choice": {"type": "integer", "enum": list(range(-1, count))},
            "reason": {"type": "string"},
        },
        "required": ["choice", "reason"],
        "additionalProperties": False,
    }


def pool(job, file_panels):
    """[(panel dict, panel id of the exam or None)] the question may belong to: the file's, then the exam's."""
    entries = [(panel, None) for panel in file_panels.values() if isinstance(panel, dict)]
    if job.exam:
        entries += [
            ({"kind": p.kind, "title": p.title, "markdown": p.markdown, "html": p.html}, p.id)
            for p in panel_store.list_panels(job.exam)
        ]
    return entries


def listing(candidate, entries):
    shown = "\n\n".join(
        f"[{position}] {panel.get('title')}: {(panel.get('markdown') or panel.get('html') or '')[:SNIPPET]}"
        for position, (panel, _) in enumerate(entries)
    )
    return f"Question:\n{completeness.describe(candidate.data)}\n\nCase studies and scenarios:\n{shown}"


def attach(candidate, panel, exam_panel_id):
    candidate.data = (
        {**candidate.data, "panel_id": exam_panel_id} if exam_panel_id else {**candidate.data, "new_panel": panel}
    )
    if exam_panel_id:
        candidate.data.pop("new_panel", None)


def works_with(candidate, panel, exam_panel_id):
    """True when the completeness check no longer flags the question with the panel attached."""
    probe = SimpleNamespace(index=candidate.index, errors={}, data={**candidate.data, "new_panel": panel})
    return candidate.index not in completeness.check([probe])


def rescue(job, candidates, file_panels):
    """Give each flagged question without a panel the case study or scenario that fixes it, when one does."""
    flagged = [c for c in candidates if c.check and not c.errors and not c.panel_key and not c.data.get("panel_id")]
    entries = pool(job, file_panels) if flagged else []
    if not entries:
        return
    for candidate in flagged:
        try:
            answer, _ = llm.chat(
                SYSTEM, [llm.text_part(listing(candidate, entries))], schema(len(entries)), effort="low", max_output=500
            )
        except llm.LlmError as error:
            logger.warning("Placing question %s with a case study failed: %r", candidate.index, error)
            continue
        choice = answer.get("choice") if isinstance(answer, dict) else None
        if not isinstance(choice, int) or not 0 <= choice < len(entries):
            continue
        panel, exam_panel_id = entries[choice]
        if works_with(candidate, panel, exam_panel_id):
            attach(candidate, panel, exam_panel_id)
            candidate.check = ""
            candidate.issues.append(
                NOTE.format(kind=str(panel.get("kind")).replace("_", " "), title=panel.get("title"))
            )
