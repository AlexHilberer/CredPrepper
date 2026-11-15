"""Admin-only auto-approve: accepts every valid, complete candidate of a processed import and queues the commit."""

from exams.imports.jobs import state
from exams.imports.jobs.new_exam import create_exam
from exams.imports.jobs.processing import WAITING
from exams.store import imports


def decide(job_id, mode):
    """Accept every valid, complete candidate and discard repeats; invalid and incomplete ones stay pending for an admin."""
    for row in imports.scan_items(job_id):
        if row["category"] == "attention" or row["incomplete"]:
            continue
        decision = "discarded" if row["category"] == "duplicate" and mode != "replace" else "accepted"
        state.set_decision_if_pending(job_id, row["index"], decision)


def run(job_id, committer):
    """Worker step after processing: decide every candidate, then hand the job to the commit as `committer`."""
    job = imports.get_job(job_id)
    if job is None or job.status != "review" or not job.auto_approve:
        return
    if any(row["decision"] in ("accepted", "added") for row in imports.scan_items(job_id)):
        return  # a repeated process message must not queue the commit again
    decide(job_id, job.mode)
    if not job.exam:
        exam = create_exam(job)
        state.set_fields(job_id, exam=exam.slug)
    state.set_fields(job_id, status="committing", stage=WAITING, committer=committer, error="")
    imports.enqueue(job_id, "commit")
