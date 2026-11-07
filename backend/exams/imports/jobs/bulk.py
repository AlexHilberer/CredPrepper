"""Bulk decisions of the review screen ("Add all clean", "Discard very likely duplicates"), applied by
the worker in batches.
"""

from django.conf import settings

from exams.store import imports

STAGE = "Updating the decisions"
OPERATIONS = {
    "accept_clean": (lambda row: row["category"] == "clean", "accepted"),
    "discard_duplicates": (
        lambda row: row["category"] == "duplicate" and row["top_score"] >= settings.SIMILARITY_STRONG,
        "discarded",
    ),
}


def pending_indexes(job_id, operation):
    wanted, _ = OPERATIONS[operation]
    return [row["index"] for row in imports.scan_items(job_id) if row["decision"] == "pending" and wanted(row)]


def run_bulk(job_id, operation):
    """Set the decision of every undecided candidate the operation covers with progress; always clears the stage."""
    job = imports.get_job(job_id)
    if job is None or job.status != "review" or operation not in OPERATIONS:
        return
    _, decision = OPERATIONS[operation]
    indexes = pending_indexes(job_id, operation)
    try:
        imports.set_progress(job_id, STAGE, 0, len(indexes))
        for position, index in enumerate(indexes, 1):
            # one guarded write per candidate, so a decision made by hand meanwhile is never overwritten
            imports.update_item(
                job_id,
                index,
                lambda stored: setattr(stored, "decision", decision) if stored.decision == "pending" else None,
            )
            if position % imports.FETCH_SIZE == 0:
                imports.set_progress(job_id, STAGE, position, len(indexes))
    finally:
        imports.set_progress(job_id, "")
