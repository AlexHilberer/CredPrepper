"""Nightly job: asks the site to queue a rebuild of every standard PDF whose exam changed since it was built."""
import logging
import os
import sys

from .fetch import make_client


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with make_client(os.environ["EXPORT_SERVICE_TOKEN"]) as client:
        response = client.post("/api/admin/exports/refresh/", json={"mode": "outdated"})
        response.raise_for_status()
        logging.info("Queued %s exports", response.json()["queued"])


if __name__ == "__main__":
    sys.exit(main())
