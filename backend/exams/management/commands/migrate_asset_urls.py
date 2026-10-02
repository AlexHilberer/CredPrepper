from django.core.management.base import BaseCommand

from exams.asset_urls import migrate


class Command(BaseCommand):
    help = "Move stored media and upload links under the Static Web Apps API prefix"

    def handle(self, **options):
        exams, panels, questions = migrate()
        self.stdout.write(f"Updated {exams} exams, {panels} panels, {questions} questions")
