import json
import logging
import time

from django.core.management.base import BaseCommand

from exams.bulk_import import bulk, commit as committing, processing
from exams.store import imports
from exams.store.clients import queue

from config.system_config import setting

logger = logging.getLogger(__name__)
VISIBILITY_SECONDS = setting("imports", "queue_visibility_seconds")
POLL_SECONDS = setting("imports", "queue_poll_seconds")


def handle_message(message):
    """Process the job a message names; a failure is stored on the job (processing is deterministic, so there is no retry)."""
    try:
        request = json.loads(message.content)
        job_id, action = request["job"], request.get("action", "process")
    except (ValueError, KeyError, TypeError):
        logger.warning("Dropped a malformed import message: %r", message.content[:200])
        return
    try:
        if action == "bulk":
            bulk.run_bulk(job_id, request.get("operation"))
        else:
            {"commit": committing.run_commit, "delete": processing.purge}.get(action, processing.process_document)(job_id)
    except Exception as error:
        logger.exception("Import %s failed", job_id)
        if imports.get_job(job_id):
            processing.fail(job_id, f"Unexpected error: {error}")  # Workaround: a job whose deletion failed shows up again as failed so it can be deleted again. See CLAUDE.md#pitfalls


class Command(BaseCommand):
    help = "Process uploaded import files from the import-requests queue (--once for a queue-triggered job, --forever locally)"

    def add_arguments(self, parser):
        parser.add_argument("--forever", action="store_true")
        parser.add_argument("--once", action="store_true")

    def handle(self, forever=False, once=False, **options):
        client = queue(imports.QUEUE)
        while True:
            messages = list(client.receive_messages(max_messages=1, visibility_timeout=VISIBILITY_SECONDS))
            for message in messages:
                client.delete_message(message)  # before the work: processing is deterministic, and a hung job must not come back forever
                handle_message(message)
            if not forever and (once or not messages):
                return
            if not messages:
                time.sleep(POLL_SECONDS)
