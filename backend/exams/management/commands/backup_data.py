from django.conf import settings
from django.core.management.base import BaseCommand

from exams.backup import export
from exams.backup.target import DEFAULT_CONTAINER, add_location_arguments, backup_container


class Command(BaseCommand):
    help = "Write a backup of all data (tables and images) to a storage container, in this account or another one"

    def add_arguments(self, parser):
        add_location_arguments(parser, "target", "to write to")
        parser.add_argument("--keep", type=int, default=None, help="backups to keep (default from system.toml)")
        parser.add_argument(
            "--include-exports", action="store_true", help="also back up the built PDFs (they can be rebuilt)"
        )

    def handle(self, target_account="", container=DEFAULT_CONTAINER, keep=None, include_exports=False, **options):
        target = backup_container(target_account, settings.BACKUP_STORAGE_CONNECTION_STRING, container)
        export.backup(target, keep=keep, include_exports=include_exports, say=self.stdout.write)
