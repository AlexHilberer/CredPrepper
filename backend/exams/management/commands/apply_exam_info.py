from django.core.management.base import BaseCommand, CommandError

from exams.exam_info import INFO_FILE, InfoError, apply_info, load_info


class Command(BaseCommand):
    help = "Fill exam descriptions, official pages and levels from the checked-in file (fields that already have a value are kept)"

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(INFO_FILE))
        parser.add_argument("--overwrite", action="store_true", help="Replace values that are already set")

    def handle(self, file, overwrite=False, **options):
        try:
            counts = apply_info(load_info(file), overwrite, self.stdout.write)
        except InfoError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Exam info: {counts['changed']} changed, {counts['unchanged']} already up to date, {counts['skipped']} skipped"))
