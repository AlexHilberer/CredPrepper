from django.conf import settings
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.core.inputs import body, parse_int
from exams.core.pagination import paginate
from exams.imports.jobs import bulk
from exams.imports.jobs.access import job_data, load_job
from exams.imports.jobs.processing import category_of
from exams.imports.matching import duplicates
from exams.imports.matching.preview import clean, preview_of
from exams.questions.serializers import question_data
from exams.store import catalog, imports, questions
from exams.store import panels as panel_store

FILTERS = {
    "all": lambda row: True,
    "attention": lambda row: row["category"] == "attention" and row["decision"] == "pending",
    "duplicate": lambda row: row["category"] == "duplicate" and row["decision"] == "pending",
    "clean": lambda row: row["category"] == "clean" and row["decision"] == "pending",
    "reveal": lambda row: row["type"] == "answer_reveal" and row["decision"] in ("pending", "accepted"),
    "accepted": lambda row: row["decision"] == "accepted",
    "discarded": lambda row: row["decision"] == "discarded",
    "incomplete": lambda row: bool(row["incomplete"]) and row["decision"] != "added",
    "added": lambda row: row["decision"] == "added",
}


def exam_of(job):
    return catalog.get_exam(job.exam) if job.exam else None


def match_cards(exam, items, permissions):
    """{(number): question card} for every question the page's candidates matched."""
    if exam is None:
        return {}
    numbers = {match["number"] for item in items for match in item.matches}
    found = questions.fetch((exam.slug, number) for number in numbers)
    panels = panel_store.get_panels(exam.slug, {question.panel_id for question in found.values() if question.panel_id})
    return {number: question_data(question, exam, panels, permissions) for (_, number), question in found.items()}


def item_data(job, exam, item, cards):
    return {
        "index": item.index,
        "category": item.category,
        "decision": item.decision,
        "edited": item.edited,
        "number": item.number or None,
        "errors": item.errors,
        "issues": item.issues,
        "check": item.check,
        "retired": item.retired,
        "source_number": item.source_number or None,
        "source_url": item.source_url or None,
        "pages": item.pages,
        "draft": item.data,
        "preview": preview_of(job, exam, item),
        "matches": [
            {"score": match["score"], "question": cards.get(match["number"])}
            for match in item.matches
            if cards.get(match["number"])
        ],
    }


def narrow(job_id, rows, kinds, text):
    """The rows whose candidate has one of the question types `kinds` and contains `text` (part of its
    question text, any case); this reads the documents.
    """
    if not kinds and not text:
        return rows
    kept = []
    for start in range(0, len(rows), imports.FETCH_SIZE):
        chunk = rows[start : start + imports.FETCH_SIZE]
        items = imports.fetch_items(job_id, [row["index"] for row in chunk])
        for row in chunk:
            item = items.get(row["index"])
            if (
                item
                and (not kinds or item.data.get("type") in kinds)
                and (not text or text in str(item.data.get("stem", "")).lower())
            ):
                kept.append(row)
    return kept


class ImportItems(APIView):
    def get(self, request, job_id):
        job = load_job(request, job_id)
        name = request.query_params.get("filter", "all")
        if name not in FILTERS:
            raise ValidationError({"filter": f"Use one of {sorted(FILTERS)}."})
        rows = [row for row in imports.scan_items(job.id) if FILTERS[name](row)]
        rows = narrow(
            job.id, rows, set(request.query_params.getlist("type")), request.query_params.get("q", "").strip().lower()
        )
        envelope, page = paginate(request, rows)
        items = imports.fetch_items(job.id, [row["index"] for row in page])
        exam = exam_of(job)
        shown = [items[row["index"]] for row in page if row["index"] in items]
        cards = match_cards(exam, shown, Permissions(request.user))
        return Response(
            {
                **envelope,
                "thresholds": {
                    "threshold": settings.SIMILARITY_THRESHOLD,
                    "strong_threshold": settings.SIMILARITY_STRONG,
                },
                "results": [item_data(job, exam, item, cards) for item in shown],
            }
        )


def load_item(request, job_id, index):
    job = load_job(request, job_id)
    if not (job.status == "review" or (job.status == "done" and not job.stage)):
        raise ValidationError({"status": "This import is not in review; open it again."})
    number = parse_int(index)
    item = imports.get_item(job.id, number) if number is not None else None
    if item is None:
        raise NotFound("Candidate not found.")
    return job, item


class ImportItemDetail(APIView):
    def patch(self, request, job_id, index):
        job, item = load_item(request, job_id, index)
        if item.decision == "added":
            raise ValidationError({"decision": "This question was already added."})
        exam = exam_of(job)
        data = dict(body(request))
        cleaned = clean(job, exam, data)
        areas = (
            exam.areas
            if exam
            else [{"id": position, "name": name} for position, name in enumerate(job.new_exam.get("areas", []), 1)]
        )
        matches = (duplicates.closest(job.exam, [data]) or [[]])[0] if job.exam else []

        def apply(stored):
            stored.data, stored.errors, stored.edited, stored.matches = data, {}, True, matches
            stored.area_name = next((area["name"] for area in areas if area["id"] == cleaned["area"]["id"]), "")
            stored.category = category_of({}, stored.top_score)

        imports.update_item(job.id, item.index, apply)
        return self.respond(job, exam, request, item.index)

    @staticmethod
    def respond(job, exam, request, index):
        item = imports.get_item(job.id, index)
        return Response(item_data(job, exam, item, match_cards(exam, [item], Permissions(request.user))))


class ImportItemDecision(APIView):
    """The answer is only the decision: the screen has already shown it, so nothing is rebuilt here."""

    def post(self, request, job_id, index):
        job, item = load_item(request, job_id, index)
        decision = body(request).get("decision")
        if decision not in ("accepted", "discarded", "pending"):
            raise ValidationError({"decision": "Choose accepted, discarded or pending."})
        if item.decision == "added":
            raise ValidationError({"decision": "This question was already added."})
        if decision == "accepted" and item.errors:
            raise ValidationError({"decision": "Fix the problems of this question before adding it."})
        imports.update_item(job.id, item.index, lambda stored: setattr(stored, "decision", decision))
        if decision != "discarded":
            imports.update_job(
                job.id, lambda stored: setattr(stored, "status", "review") if stored.status == "done" else None
            )
        return Response({"index": item.index, "decision": decision})


class ImportBulk(APIView):
    """Queue "accept every undecided clean candidate" or "discard every undecided very likely
    duplicate"; the worker applies it and reports progress.
    """

    def post(self, request, job_id):
        job = load_job(request, job_id)
        operation = body(request).get("action")
        if operation not in bulk.OPERATIONS:
            raise ValidationError({"action": "Choose accept_clean or discard_duplicates."})
        if job.status != "review" or job.stage:
            raise ValidationError({"status": "This import is busy; try again in a moment."})
        count = len(bulk.pending_indexes(job.id, operation))
        if count:
            imports.set_progress(job.id, bulk.STAGE, 0, count)
            try:
                imports.enqueue(job.id, "bulk", operation=operation)
            except Exception:
                imports.set_progress(job.id, "")
                raise
        return Response({"queued": count, **job_data(imports.get_job(job.id))}, status=202)
