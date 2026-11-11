from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from exams.management.commands.ensure_sql_users import statements

GUID = "11111111-2222-3333-4444-555555555555"


class EnsureSqlUsersTests(SimpleTestCase):
    def test_a_spec_becomes_a_create_user_and_one_grant_per_role(self):
        sql = statements(f"id-api-ab12:{GUID}:db_datareader,db_datawriter")
        self.assertIn(
            f"CREATE USER [id-api-ab12] WITH SID = CONVERT(varbinary(16), CAST('{GUID}' AS uniqueidentifier)), TYPE = E",
            sql[0],
        )
        self.assertEqual(
            sql[1:],
            [
                "ALTER ROLE [db_datareader] ADD MEMBER [id-api-ab12]",
                "ALTER ROLE [db_datawriter] ADD MEMBER [id-api-ab12]",
            ],
        )

    def test_unsafe_names_unknown_roles_and_missing_roles_are_refused(self):
        for spec in (
            f"a];DROP TABLE x;--:{GUID}:db_owner",
            f"name:{GUID}:sysadmin",
            "name",
            "name::db_owner",
            f"name:{GUID}:",
        ):
            with self.assertRaises(CommandError):
                statements(spec)

    def test_the_command_runs_every_statement_on_the_connection(self):
        cursor = mock.MagicMock()
        with mock.patch("exams.management.commands.ensure_sql_users.connection") as connection:
            connection.cursor.return_value.__enter__.return_value = cursor
            out = StringIO()
            call_command("ensure_sql_users", f"one:{GUID}:db_datareader", f"two:{GUID}:db_datawriter", stdout=out)
        self.assertEqual(cursor.execute.call_count, 4)
        self.assertIn("2 database users", out.getvalue())
