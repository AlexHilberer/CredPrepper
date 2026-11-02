from rest_framework.exceptions import NotFound

from ..store import imports


def load_job(request, job_id):
    """The job when it is the user's own or the user is an admin; anything else looks like it does not exist."""
    job = imports.get_job(job_id)
    if job is None or not (request.user.is_admin or job.user == request.user.username):
        raise NotFound("Import not found.")
    return job


def job_data(job):
    return {
        "id": job.id, "user": job.user, "kind": job.kind, "filename": job.filename, "status": job.status, "exam": job.exam or None,
        "new_exam": job.new_exam or None, "stage": job.stage, "error": job.error, "counts": job.counts,
        "created_at": job.created_at, "updated_at": job.updated_at,
    }
