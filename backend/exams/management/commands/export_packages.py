from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from exams.backup import packages
from exams.store import catalog


class Command(BaseCommand):
    help = "Write the question bank as upload packages (the inverse of upload_packages) for git or a fresh system"

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--exam", action="append", default=[], help="exam slug; repeat for several")
        parser.add_argument("--provider", help="provider slug")
        parser.add_argument("--zip", action="store_true", help="also write <folder>.zip")
        parser.add_argument("--only-verified", action="store_true", help="leave out unverified questions")
        parser.add_argument("--include-retired", action="store_true", help="write retired questions too")

    def handle(self, folder, exam=(), provider=None, zip=False, only_verified=False, include_retired=False, **options):
        known = {item.slug: item for item in catalog.list_exams()}
        unknown = [slug for slug in exam if slug not in known]
        if unknown:
            raise CommandError(f"Unknown exam: {', '.join(unknown)}")
        chosen = [
            item
            for slug, item in sorted(known.items())
            if (not exam or slug in exam) and (not provider or item.provider == provider)
        ]
        if not chosen:
            raise CommandError("No exam matches.")
        count = packages.export_packages(
            folder,
            chosen,
            only_verified,
            include_retired,
            merge=bool(exam or provider),
            say=self.stdout.write,
        )
        self.stdout.write(f"{count} exams written to {Path(folder)}")
        if zip:
            self.stdout.write(f"Zip: {packages.zip_folder(folder)}")
