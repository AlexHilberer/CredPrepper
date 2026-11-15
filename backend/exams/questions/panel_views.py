"""Admins and the maintainers of an exam read and edit its case studies and scenarios; a panel keeps
its id, so the questions that use it stay linked.
"""

import re

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.catalog.lookups import load_exam
from exams.core.inputs import body
from exams.core.text import plain_text
from exams.questions.question_validation import MAX_LONG_TEXT
from exams.store import lifecycle, panels, questions
from exams.store.records import PANEL_KINDS

MAX_PANEL_CHARS = MAX_LONG_TEXT * 5
PANEL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")  # Table Storage refuses some characters in a row key


PREVIEW_CHARS = 140


def question_lists(exam):
    """{panel id: [the exam's questions that use it, by number]} with what a maintainer needs to find
    each one (retired ones too, deleted ones never).
    """
    rows = [row for row in questions.scan(exam.slug, retired="show") if row["panel_id"]]
    stems = {
        question.number: question.stem
        for question in questions.fetch((exam.slug, row["number"]) for row in rows).values()
    }
    areas = {area["id"]: area["name"] for area in exam.areas}
    found = {}
    for row in sorted(rows, key=lambda row: row["number"]):
        text = plain_text(stems.get(row["number"], ""))[0]
        found.setdefault(row["panel_id"], []).append(
            {
                "id": f"{exam.slug}.{row['number']}",
                "number": row["number"],
                "status": row["status"],
                "retired": bool(row["retired"]),
                "area": areas.get(row["area_id"]),
                "preview": text[:PREVIEW_CHARS],
            }
        )
    return found


def panel_data(panel, lists):
    used = lists.get(panel.id, [])
    return {
        "id": panel.id,
        "kind": panel.kind,
        "title": panel.title,
        "text": panel.markdown or panel.html,
        "is_html": bool(panel.html and not panel.markdown),
        "questions": len(used),
        "question_list": used,
    }


def require_exam_maintainer(request, slug):
    exam = load_exam(slug)
    require_maintainer(
        Permissions(request.user),
        slug,
        "Only admins and the maintainers of this exam can change its case studies and scenarios.",
    )
    return exam


class ExamPanels(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        lists = question_lists(require_exam_maintainer(request, slug))
        found = sorted(panels.list_panels(slug), key=lambda panel: (panel.kind, panel.title.lower()))
        return Response([panel_data(panel, lists) for panel in found])


class ExamPanelDetail(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, slug, panel_id):
        exam = require_exam_maintainer(request, slug)
        panel = panels.get_panel(slug, panel_id) if PANEL_ID.match(panel_id) else None
        if panel is None:
            raise NotFound("Case study or scenario not found.")
        data = body(request)
        title, text, kind = data.get("title"), data.get("text"), data.get("kind", panel.kind)
        errors = {}
        if not isinstance(title, str) or not title.strip() or len(title) > 255:
            errors["title"] = "Give it a title of up to 255 characters."
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_PANEL_CHARS:
            errors["text"] = f"Write the text, up to {MAX_PANEL_CHARS:,} characters."
        if kind not in PANEL_KINDS:
            errors["kind"] = "Choose case study or scenario."
        if errors:
            raise ValidationError(errors)
        old_kind = panel.kind
        panel.title, panel.kind, panel.markdown, panel.html = title.strip(), kind, text, ""
        panels.save_panel(panel)
        if kind != old_kind:
            linked = questions.fetch(
                (slug, row["number"]) for row in questions.scan(slug, True, "show") if row["panel_id"] == panel.id
            )
            for question in linked.values():
                question.panel_kind = kind
            questions.save_questions(linked.values())
        lifecycle.recount(slug)  # the PDFs show the panels, so they are outdated now
        return Response(panel_data(panel, question_lists(exam)))
