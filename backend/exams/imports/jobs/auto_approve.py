"""Admin-only auto-approve: accepts every valid candidate of a processed import and queues the commit."""

from exams.imports.jobs.new_exam import create_exam
from exams.imports.jobs.processing import WAITING
from exams.store import imports


def decide(job_id):
    """Accept every candidate without errors and discard the invalid ones, one guarded write each."""
    for row in imports.scan_items(job_id):
        decision = "discarded" if row["category"] == "attention" else "accepted"
        imports.update_item(
            job_id,
            row["index"],
            lambda stored: setattr(stored, "decision", decision) if stored.decision == "pending" else None,
        )


def run(job_id, committer):
    """Worker step after processing: decide every candidate, then hand the job to the commit as `committer`."""
    job = imports.get_job(job_id)
    if job is None or job.status != "review" or not job.auto_approve:
        return
    decide(job_id)
    if not job.exam:
        exam = create_exam(job)
        imports.update_job(job_id, lambda stored: setattr(stored, "exam", exam.slug))
    imports.update_job(
        job_id,
        lambda stored: (
            setattr(stored, "status", "committing"),
            setattr(stored, "stage", WAITING),
            setattr(stored, "committer", committer),
            setattr(stored, "error", ""),
        ),
    )
    imports.enqueue(job_id, "commit")
