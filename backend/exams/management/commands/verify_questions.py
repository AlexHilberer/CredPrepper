import json

from django.core.management.base import BaseCommand, CommandError

from exams.questions import verification
from exams.store import catalog, questions
from exams.store.clients import queue

QUEUE = "verify-requests"


class Command(BaseCommand):
    help = "Queue the questions of an exam that have no current check for the verifier agent (one message per exam)"

    def add_arguments(self, parser):
        parser.add_argument("exam", help="Exam slug")
        parser.add_argument("--limit", type=int, default=0, help="At most this many questions (a pilot)")
        parser.add_argument(
            "--number", type=int, action="append", help="Check this question again (repeat for several)"
        )

    def handle(self, exam, limit=0, number=None, **options):
        if not catalog.get_exam(exam):
            raise CommandError(f"No exam {exam!r}.")
        if number:
            missing = [n for n in number if questions.get_question(exam, n) is None]
            if missing:
                raise CommandError(f"No question {missing} in {exam}.")
        numbers = sorted(set(number)) if number else verification.pending(exam, limit)
        if not numbers:
            self.stdout.write(f"{exam}: nothing to check")
            return
        queue(QUEUE).send_message(json.dumps({"exam": exam, "numbers": numbers}))
        self.stdout.write(f"{exam}: queued {len(numbers)} questions")
