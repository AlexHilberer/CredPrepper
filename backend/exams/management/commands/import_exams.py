from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from exams.importer import ImportConflict, find_exam_files, import_exam
from exams.models import Exam


class Command(BaseCommand):
    help = "Import exam banks from <data_dir>/<provider>/<exam>/<exam>.json"

    def add_arguments(self, parser):
        parser.add_argument("data_dir")
        parser.add_argument("--if-empty", action="store_true", help="Only import when the database has no exams yet")

    def handle(self, data_dir, if_empty=False, **options):
        if not Path(data_dir).is_dir():
            raise CommandError(f"Data directory not found: {data_dir}")
        if if_empty and Exam.objects.exists():
            self.stdout.write("Database already contains exams, skipping import")
            return
        exam_total = question_total = 0
        for exam_file in find_exam_files(data_dir):
            try:
                exam, count = import_exam(exam_file)
            except ImportConflict as conflict:
                raise CommandError(str(conflict)) from conflict
            exam_total += 1
            question_total += count
            self.stdout.write(f"{exam.provider.slug}/{exam.slug}: {count} questions")
        self.stdout.write(self.style.SUCCESS(f"Imported {exam_total} exams, {question_total} questions"))
