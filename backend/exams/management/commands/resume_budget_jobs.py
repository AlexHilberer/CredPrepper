from datetime import datetime, timedelta, timezone

from django.core.management.base import BaseCommand
from rest_framework.exceptions import ValidationError

from exams.ai import budget, embeddings
from exams.imports.jobs.views import restart_processing
from exams.questions import verification
from exams.store import catalog, checks, imports


class Command(BaseCommand):
    help = "After the model budget resets: queue stopped imports and verifier checks again and embed what is missing."

    def handle(self, **options):
        now = datetime.now(timezone.utc)
        reset = budget.last_reset(now)
        self.stdout.write(f"Resumed {self.resume_imports(reset.isoformat())} import(s).")
        self.stdout.write(f"Queued {self.resume_checks(reset.isoformat())} verifier check(s).")
        if now - reset < timedelta(days=1):  # embeddings are best-effort, so they are caught up once per reset
            self.stdout.write(f"Embedded {self.catch_up_embeddings()} question(s).")

    def resume_imports(self, reset):
        resumed = 0
        for job in imports.list_jobs():
            if job.status != "failed" or job.reason != "budget" or job.updated_at >= reset:
                continue
            try:
                restart_processing(job)
            except ValidationError as error:
                self.stderr.write(f"Import {job.id} could not be resumed: {error.detail}")
                continue
            resumed += 1
        return resumed

    def resume_checks(self, reset):
        queued = 0
        for exam in catalog.list_exams():
            numbers = [
                check.number
                for check in checks.list_checks(exam.slug)
                if check.verdict == "failed" and budget.CHECK_NOTE in check.explanation and check.checked_at < reset
            ]
            if numbers:
                verification.enqueue(exam.slug, numbers)
                queued += len(numbers)
        return queued

    def catch_up_embeddings(self):
        return sum(embeddings.refresh_exam(exam.slug)["embedded"] for exam in catalog.list_exams())
