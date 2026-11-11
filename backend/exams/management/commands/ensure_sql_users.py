import re

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
ROLES = ("db_datareader", "db_datawriter", "db_ddladmin", "db_owner")


def statements(spec):
    """The SQL that creates the database user of a managed identity and grants its roles; spec is `name:role,role`."""
    name, _, roles = spec.partition(":")
    names = [role for role in roles.split(",") if role]
    if not NAME.match(name) or not names or any(role not in ROLES for role in names):
        raise CommandError(f"Use name:role[,role] with roles from {ROLES}, not {spec!r}")
    create = f"IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'{name}') CREATE USER [{name}] FROM EXTERNAL PROVIDER"
    return [create] + [f"ALTER ROLE [{role}] ADD MEMBER [{name}]" for role in names]


class Command(BaseCommand):
    help = "Create the database users of managed identities (run as the SQL Entra admin): name:role[,role] ..."

    def add_arguments(self, parser):
        parser.add_argument("users", nargs="+")

    def handle(self, users, **options):
        plan = [statement for spec in users for statement in statements(spec)]
        with connection.cursor() as cursor:
            for statement in plan:
                cursor.execute(statement)
        self.stdout.write(f"{len(users)} database users are ready")
