"""Small writers for the stored state of an import job and its items."""

from exams.store import imports


def assign(record, **fields):
    for name, value in fields.items():
        setattr(record, name, value)


def set_fields(job_id, **fields):
    imports.update_job(job_id, lambda stored: assign(stored, **fields))


def set_item_fields(job_id, index, **fields):
    imports.update_item(job_id, index, lambda stored: assign(stored, **fields))


def set_decision_if_pending(job_id, index, decision):
    """A decision made by hand meanwhile is never overwritten."""
    imports.update_item(
        job_id, index, lambda stored: assign(stored, decision=decision) if stored.decision == "pending" else None
    )


def progress_every(job_id, template, step=10):
    """A progress callback that writes every `step` items, with `template` formatted from done and total."""
    return lambda done, total: (
        done % step == 0 and imports.set_progress(job_id, template.format(done=done, total=total), done, total)
    )
