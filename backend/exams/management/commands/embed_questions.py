from django.core.management.base import BaseCommand, CommandError

from exams.ai import embeddings
from exams.store import catalog


class Command(BaseCommand):
    help = "Embed every question that has no current vector (safe to repeat), or with --check only report the coverage"

    def add_arguments(self, parser):
        parser.add_argument("--exam", help="Only this exam slug")
        parser.add_argument("--batch", type=int, default=embeddings.BATCH, help="Questions per Foundry call")
        parser.add_argument(
            "--check", action="store_true", help="Read-only report; exit status 1 if a question is missing or stale"
        )

    def handle(self, exam=None, batch=embeddings.BATCH, check=False, **options):
        if not embeddings.is_enabled():
            raise CommandError(
                "Embeddings are off: set FOUNDRY_ENDPOINT (and the key and deployment), or FOUNDRY_ENDPOINT=fake."
            )
        slugs = [exam] if exam else [item.slug for item in catalog.list_exams()]
        if exam and catalog.get_exam(exam) is None:
            raise CommandError(f"No exam {exam!r}.")
        totals = {"questions": 0, "current": 0, "missing": 0, "stale": 0, "embedded": 0, "failed": 0}
        for slug in slugs:
            counts, _ = embeddings.coverage(slug)
            if check:
                self.stdout.write(
                    f"{slug}: {counts['questions']} questions, {counts['current']} with a current vector, "
                    f"{counts['missing']} missing, {counts['stale']} stale"
                )
            else:
                counts = {**counts, **embeddings.refresh_exam(slug, batch)}
                self.stdout.write(
                    f"{slug}: {counts['embedded']} embedded, {counts['current']} unchanged"
                    + (f", {counts['failed']} failed" if counts["failed"] else "")
                )
            for name in totals:
                totals[name] += counts.get(name, 0)
        if check:
            self.stdout.write(
                f"Total: {totals['questions']} questions, {totals['current']} with a current vector, "
                f"{totals['missing']} missing, {totals['stale']} stale"
            )
            if totals["missing"] or totals["stale"]:
                raise CommandError("Some questions have no current vector.")
        else:
            self.stdout.write(f"Total: {totals['embedded']} embedded, {totals['current']} unchanged")
            if totals["failed"]:
                raise CommandError(f"{totals['failed']} questions could not be embedded; run again.")
