"""Weekly job: asks the site to queue a rebuild of the missing, outdated and failed PDFs, one exam per request to
stay under the 45 s request limit.
"""

import logging
import os
import sys

import httpx

from .fetch import get_json, make_client

ATTEMPTS = 2
REQUEST_ERRORS = (httpx.HTTPError, ValueError, KeyError)


def queue_exam(client, slug):
    for attempt in range(ATTEMPTS):
        try:
            response = client.post("/api/admin/exports/refresh/", json={"mode": "outdated", "exam": slug})
            response.raise_for_status()
            return response.json()["queued"]
        except REQUEST_ERRORS:
            if attempt == ATTEMPTS - 1:
                raise


def queue_all(client):
    """Returns (queued count, slugs of the exams that failed)."""
    queued, failed = 0, []
    for exam in get_json(client, "/api/exams/"):
        try:
            queued += queue_exam(client, exam["slug"])
        except REQUEST_ERRORS as error:
            logging.error("Exam %s failed: %s", exam["slug"], error)
            failed.append(exam["slug"])
    return queued, failed


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with make_client(os.environ["EXPORT_SERVICE_TOKEN"]) as client:
        queued, failed = queue_all(client)
    logging.info("Queued %s exports", queued)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
