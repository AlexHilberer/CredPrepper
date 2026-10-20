from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Apply every checked-in data file (question edits, then exam info) without re-importing"

    def handle(self, **options):
        call_command("apply_question_edits", stdout=self.stdout)
        call_command("apply_exam_info", stdout=self.stdout)
