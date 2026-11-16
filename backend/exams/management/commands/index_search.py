from django.core.management.base import BaseCommand

from exams.management.slugs import exam_slugs
from exams.store import questions


class Command(BaseCommand):
    help = "Write the `search` column of every question that has none (safe to repeat; an interrupted run resumes)"

    def add_arguments(self, parser):
        parser.add_argument("--exam", help="Only this exam slug")

    def handle(self, exam=None, **options):
        total = 0
        for slug in exam_slugs(exam):
            missing = [number for (_, number), text in questions.search_texts(slug).items() if text is None]
            total += questions.index_search(slug, missing)
            self.stdout.write(f"{slug}: {len(missing)} indexed")
        self.stdout.write(f"Total: {total} indexed")
