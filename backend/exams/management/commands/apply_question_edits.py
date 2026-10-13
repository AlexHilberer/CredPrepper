from django.core.management.base import BaseCommand, CommandError

from exams.question_edits import EDITS_FILE, EditError, apply_edits, load_edits


class Command(BaseCommand):
    help = "Apply the checked-in question edits (converted hotspot questions, areas, accepted problems); safe to repeat"

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(EDITS_FILE))

    def handle(self, file, **options):
        try:
            counts = apply_edits(load_edits(file), self.stdout.write)
        except EditError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Question edits: {counts['changed']} changed, {counts['unchanged']} already up to date, {counts['skipped']} skipped"))
