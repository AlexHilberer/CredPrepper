import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

from exams.backup import layout, restore


class Command(BaseCommand):
    help = "On an empty system, restore the newest backup archive in a folder without the embeddings (used at start-up)"

    def add_arguments(self, parser):
        parser.add_argument("folder", help="folder holding certprepper-<stamp>.zip files")

    def handle(self, folder, **options):
        archives = sorted(
            name for name in (os.listdir(folder) if os.path.isdir(folder) else []) if layout.stamp_of(name)
        )
        if not archives:
            self.stdout.write(f"No backup archive in {folder}.")
        elif not restore.is_empty():
            self.stdout.write("The system already holds data; no backup restored.")
        else:
            call_command(
                "restore_data",
                "--file",
                os.path.join(folder, archives[-1]),
                "--skip-tables",
                "embeddings",
                stdout=self.stdout,
            )
