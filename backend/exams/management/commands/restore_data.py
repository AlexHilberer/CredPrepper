from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from exams.backup import restore
from exams.backup.target import DEFAULT_CONTAINER, add_location_arguments, backup_container


class Command(BaseCommand):
    help = "Restore a backup (tables and images) into this system, normally a fresh one"

    def add_arguments(self, parser):
        add_location_arguments(parser, "source", "holding the backup")
        parser.add_argument(
            "--backup", default="latest", help="name of the backup, such as 20261103T020000Z (default: the latest)"
        )
        parser.add_argument(
            "--overwrite", action="store_true", help="write the backup over a system that already holds data"
        )

    def handle(self, source_account="", container=DEFAULT_CONTAINER, backup="latest", overwrite=False, **options):
        source = backup_container(source_account, settings.BACKUP_STORAGE_CONNECTION_STRING, container)
        try:
            restore.restore(source, backup, overwrite, say=self.stdout.write)
        except restore.RestoreRefused as refusal:
            raise CommandError(str(refusal)) from refusal
