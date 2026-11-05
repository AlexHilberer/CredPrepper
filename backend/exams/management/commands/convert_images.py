from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from exams import image_text
from exams.bulk_import import llm
from exams.store import catalog, lifecycle, questions


class Command(BaseCommand):
    help = (
        "Replace pictures that are only a table, code or text in questions by Markdown (keeps the "
        "Verified status); --revert puts the originals back, --dry-run only reports"
    )

    def add_arguments(self, parser):
        parser.add_argument("--exam", help="Only this exam slug")
        parser.add_argument("--limit", type=int, help="At most this many questions per exam")
        parser.add_argument("--dry-run", action="store_true", help="Ask the model and report, change nothing")
        parser.add_argument(
            "--revert", action="store_true", help="Restore the original text of every question converted before"
        )

    def handle(self, exam=None, limit=None, dry_run=False, revert=False, **options):
        if exam and catalog.get_exam(exam) is None:
            raise CommandError(f"No exam {exam!r}.")
        slugs = [exam] if exam else [item.slug for item in catalog.list_exams()]
        if revert:
            return self.revert(slugs)
        if not self.has_model():
            raise CommandError("The model is not configured: set FOUNDRY_ENDPOINT and FOUNDRY_API_KEY.")
        totals = {}
        for slug in slugs:
            counts = image_text.run(slug, limit=limit, dry_run=dry_run, report=self.stdout.write)
            if counts["images"]:
                self.stdout.write(f"{slug}: {counts}")
            for name, value in counts.items():
                totals[name] = totals.get(name, 0) + value
        self.stdout.write(f"Total: {totals}")

    def has_model(self):
        return settings.FOUNDRY_ENDPOINT == llm.FAKE or bool(settings.FOUNDRY_ENDPOINT and settings.FOUNDRY_API_KEY)

    def revert(self, slugs):
        restored = 0
        for slug in slugs:
            rows = questions.scan(slug, retired="show")
            changed = False
            for question in questions.fetch((slug, row["number"]) for row in rows).values():
                if image_text.revert_question(question):
                    questions.save_question(question)
                    restored += 1
                    changed = True
            if changed:
                lifecycle.recount(slug)
        self.stdout.write(f"Restored {restored} questions.")
