from django.core.management.base import BaseCommand

from exams.imports.pdf import archive as pdf_archive


class Command(BaseCommand):
    help = (
        "Copy the PDFs of existing imports (and what was read from them) into the archive that "
        "deleting an import does not touch; safe to repeat"
    )

    def handle(self, **options):
        self.stdout.write(f"Archived {pdf_archive.backfill()} PDFs.")
