from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from exams.exam_info import InfoError, apply_info, load_info
from exams.importer import ImportConflict, find_exam_files, import_exam
from exams.question_edits import EditError, apply_edits, load_edits
from exams.store import catalog


class Command(BaseCommand):
    help = "Import exam banks from <data_dir>/<provider>/<exam>/<exam>.json"

    def add_arguments(self, parser):
        parser.add_argument("data_dir")
        parser.add_argument("--if-empty", action="store_true", help="Only import when storage has no exams yet")
        parser.add_argument("--skip-images", action="store_true", help="Do not copy images to blob storage")
        parser.add_argument("--skip-info", action="store_true", help="Do not fill levels, descriptions and official pages from the checked-in file")

    def handle(self, data_dir, if_empty=False, skip_images=False, skip_info=False, **options):
        if not Path(data_dir).is_dir():
            raise CommandError(f"Data directory not found: {data_dir}")
        if if_empty and catalog.list_exams(include_deleted=True):
            self.stdout.write("Storage already contains exams, skipping import")
            return
        exam_total = question_total = 0
        for exam_file in find_exam_files(data_dir):
            try:
                exam, count = import_exam(exam_file, with_images=not skip_images)
            except ImportConflict as conflict:
                raise CommandError(str(conflict)) from conflict
            if exam.deleted_at:
                self.stdout.write(f"{exam.provider}/{exam.slug}: skipped, it is deleted")
                continue
            exam_total += 1
            question_total += count
            self.stdout.write(f"{exam.provider}/{exam.slug}: {count} questions")
        self.stdout.write(self.style.SUCCESS(f"Imported {exam_total} exams, {question_total} questions"))
        try:
            counts = apply_edits(load_edits(), self.stdout.write)
        except EditError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Question edits: {counts['changed']} changed, {counts['unchanged']} already up to date, {counts['skipped']} skipped"))
        if skip_info:
            return
        try:
            info = apply_info(load_info())
        except InfoError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Exam info: {info['changed']} changed, {info['unchanged']} already up to date, {info['skipped']} skipped"))
