"""Reads one window of pages with the model; every result is stored, so a repeated run skips finished windows."""

import json

from django.conf import settings

from ..store import files
from . import llm
from .pdf_prompts import EXTRACT_SHOTS, EXTRACT_SYSTEM, WINDOW_SCHEMA

SYSTEM = EXTRACT_SYSTEM + EXTRACT_SHOTS
ATTEMPTS = 2


def page_blob(job_id, page, extension):
    return f"{job_id}/pages/p{page:04d}.{extension}"


def window_blob(job_id, first, last):
    return f"{job_id}/windows/{first:04d}-{last:04d}.json"


def window_parts(job_id, first, last):
    parts = [llm.text_part(f"Pages in this window: {list(range(first, last + 1))}")]
    for page in range(first, last + 1):
        parts.append(llm.text_part(f"--- page {page} ---"))
        text = files.get("imports", page_blob(job_id, page, "txt"))
        if text:
            parts.append(llm.text_part(text.decode(errors="replace")))
        image = files.get("imports", page_blob(job_id, page, "jpg"))
        if image:
            parts.append(llm.image_part(image))
    return parts


def read_window(job_id, first, last):
    """(items, Usage) of a window; finished windows come from storage with no usage; raises
    llm.LlmError after the attempts.
    """
    stored = files.get("imports", window_blob(job_id, first, last))
    if stored is not None:
        return json.loads(stored)["items"], llm.Usage()
    parts = window_parts(job_id, first, last)
    failure = None
    for _ in range(ATTEMPTS):
        try:
            answer, usage = llm.chat(
                SYSTEM, parts, WINDOW_SCHEMA, deployment=settings.FOUNDRY_EXTRACT_DEPLOYMENT, effort="low"
            )
        except llm.LlmError as error:
            failure = error
            continue
        files.put("imports", window_blob(job_id, first, last), json.dumps(answer).encode(), "application/json")
        return answer["items"], usage
    raise failure
