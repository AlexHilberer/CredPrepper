from datetime import datetime, timedelta, timezone

from rest_framework.exceptions import NotFound, ValidationError

from ..store import imports


def load_job(request, job_id):
    """The job when it is the user's own or the user is an admin; anything else looks like it does not exist."""
    job = imports.get_job(job_id)
    if job is None or job.status == "deleting" or not (request.user.is_admin or job.user == request.user.username):
        raise NotFound("Import not found.")
    return job


STALE_HOURS = 2


def is_stalled(job):
    """A running job nobody has touched for hours: its worker is gone."""
    if job.status not in ("processing", "committing"):
        return False
    return datetime.now(timezone.utc) - datetime.fromisoformat(job.updated_at) > timedelta(hours=STALE_HOURS)


ABANDONED_AFTER = timedelta(minutes=30)  # an upload that received nothing for this long was interrupted


def is_abandoned(job):
    return job.status == "uploading" and datetime.now(timezone.utc) - datetime.fromisoformat(job.updated_at) > ABANDONED_AFTER


def start_deleting(job):
    """Hides the job at once and has a worker remove its rows and files; the person does not wait for that."""
    previous = job.status

    def mark(stored):
        stored.status = "deleting"

    imports.update_job(job.id, mark)
    try:
        imports.enqueue(job.id, "delete")
    except Exception:
        imports.update_job(job.id, lambda stored: setattr(stored, "status", previous))
        raise


def visible_jobs(jobs):
    """The jobs to show: interrupted uploads are sent for deletion (nobody has to remove them by hand) and deleted ones are gone."""
    shown = []
    for job in jobs:
        if is_abandoned(job):
            start_deleting(job)
        elif job.status != "deleting":
            shown.append(job)
    return shown


MAX_ACTIVE_JOBS = 3
ACTIVE = ("uploading", "uploaded", "processing", "committing")


def check_capacity(user):
    """A person can have a few imports in flight at once (admins are not limited); each one can cost model tokens."""
    if user.is_admin:
        return
    active = [job for job in visible_jobs(imports.list_jobs(user.username)) if job.status in ACTIVE and not is_stalled(job)]
    if len(active) >= MAX_ACTIVE_JOBS:
        raise ValidationError({"status": f"You have {MAX_ACTIVE_JOBS} imports in progress; finish or delete one first."})


def job_data(job):
    stalled = is_stalled(job)
    return {
        "id": job.id, "user": job.user, "kind": job.kind, "filename": job.filename, "status": "failed" if stalled else job.status, "exam": job.exam or None,
        "new_exam": job.new_exam or None, "stage": job.stage, "error": "This import stopped unexpectedly; delete it and upload the file again." if stalled else job.error, "counts": job.counts, "warnings": job.warnings, "progress": {"done": job.done, "total": job.total},
        "created_at": job.created_at, "updated_at": job.updated_at,
    }
