from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from exams.importer import ImportConflict, find_exam_files, import_exam


class Command(BaseCommand):
    help = "Import exam banks from <data_dir>/<provider>/<exam>/<exam>.json"

    def add_arguments(self, parser):
        parser.add_argument("data_dir")

    def handle(self, data_dir, **options):
        if not Path(data_dir).is_dir():
            raise CommandError(f"Data directory not found: {data_dir}")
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
