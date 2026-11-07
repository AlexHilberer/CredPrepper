"""Keeps every uploaded PDF and what the pipeline read from it (windows, answer lookups, outcome) for debugging and improving the pipeline.

Lives under `archive/<job>/` in the imports container, which deleting an import never touches. Failures here are logged and never fail an import."""

import json
import logging
import os
import tempfile

from exams.imports.jobs.processing import download, source_name
from exams.store import files, imports

logger = logging.getLogger(__name__)

ARCHIVE = "archive"
KEPT_FOLDERS = ("windows", "answers")


def key(job_id, name):
    return f"{ARCHIVE}/{job_id}/{name}"


def put_json(job_id, name, data):
    files.put("imports", key(job_id, name), json.dumps(data, indent=1, ensure_ascii=False).encode(), "application/json")


def keep_source(job, pdf_path):
    """Copies the uploaded PDF and a description of the upload; best effort."""
    try:
        files.put_file("imports", key(job.id, "source.pdf"), pdf_path, "application/pdf")
        put_json(
            job.id,
            "upload.json",
            {
                "job": job.id,
                "filename": job.filename,
                "user": job.user,
                "exam": job.exam,
                "new_exam": job.new_exam,
                "size": os.path.getsize(pdf_path),
                "created_at": job.created_at,
            },
        )
    except Exception as error:
        logger.warning("Could not archive the PDF of import %s: %r", job.id, error)


def keep_results(job_id):
    """Copies what the model read (windows, answer lookups) and how the run ended; best effort, repeatable."""
    try:
        for folder in KEPT_FOLDERS:
            for name in files.names("imports", f"{job_id}/{folder}/"):
                data = files.get("imports", name)
                if data is not None:
                    files.put("imports", key(job_id, name.removeprefix(f"{job_id}/")), data, "application/json")
        job = imports.get_job(job_id)
        if job is not None:
            put_json(
                job_id,
                "outcome.json",
                {
                    "status": job.status,
                    "error": job.error,
                    "warnings": job.warnings,
                    "stage": job.stage,
                    "counts": job.counts,
                    "tokens_in": job.tokens_in,
                    "tokens_out": job.tokens_out,
                    "updated_at": job.updated_at,
                },
            )
    except Exception as error:
        logger.warning("Could not archive the results of import %s: %r", job_id, error)


def backfill():
    """Archives the PDFs of imports that still exist and were not archived yet; returns the number of PDFs copied."""
    copied = 0
    for job in imports.list_jobs():
        if job.kind != "pdf" or files.size_of("imports", source_name(job.id)) is None:
            continue
        if files.get("imports", key(job.id, "upload.json")) is None:
            handle, path = tempfile.mkstemp(suffix=".pdf")
            os.close(handle)
            try:
                if download(job.id, path):
                    keep_source(job, path)
                    copied += 1
            finally:
                os.unlink(path)
        keep_results(job.id)
    return copied
