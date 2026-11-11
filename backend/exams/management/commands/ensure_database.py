import time

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections

WAIT_SECONDS = 90


class Command(BaseCommand):
    help = "With STORE_BACKEND=sql: wait for SQL Server, create the database if missing (local use) and migrate"

    def handle(self, **options):
        if settings.STORE_BACKEND != "sql":
            self.stdout.write("STORE_BACKEND is not sql, nothing to do")
            return
        name = settings.DATABASES["default"]["NAME"]
        master = {**settings.DATABASES["default"], "NAME": "master"}
        connections.databases["master"] = master
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            try:
                connection = connections["master"]
                connection.ensure_connection()
                connection.connection.autocommit = True
                with connection.cursor() as cursor:
                    cursor.execute(f"IF DB_ID(N'{name}') IS NULL CREATE DATABASE [{name}]")
                break
            except Exception as error:
                if time.monotonic() > deadline:
                    raise CommandError(f"SQL Server did not become available: {error}") from error
                time.sleep(3)
        connections["master"].close()
        call_command("migrate", stdout=self.stdout)
        self.stdout.write("Database is ready")
