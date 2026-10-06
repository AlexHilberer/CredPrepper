"""Weekly job: asks the site to queue a rebuild of every PDF, one exam per request to stay under the 45 s request limit."""
import logging
import os
import sys

from .fetch import get_json, make_client


def queue_all(client):
    queued = 0
    for exam in get_json(client, "/api/exams/"):
        response = client.post("/api/admin/exports/refresh/", json={"mode": "all", "exam": exam["slug"]})
        response.raise_for_status()
        queued += response.json()["queued"]
    return queued


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with make_client(os.environ["EXPORT_SERVICE_TOKEN"]) as client:
        logging.info("Queued %s exports", queue_all(client))


if __name__ == "__main__":
    sys.exit(main())
