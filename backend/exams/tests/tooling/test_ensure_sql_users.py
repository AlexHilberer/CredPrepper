from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from exams.management.commands.ensure_sql_users import statements


class EnsureSqlUsersTests(SimpleTestCase):
    def test_a_spec_becomes_a_create_user_and_one_grant_per_role(self):
        sql = statements("id-api-ab12:db_datareader,db_datawriter")
        self.assertIn("CREATE USER [id-api-ab12] FROM EXTERNAL PROVIDER", sql[0])
        self.assertEqual(
            sql[1:],
            [
                "ALTER ROLE [db_datareader] ADD MEMBER [id-api-ab12]",
                "ALTER ROLE [db_datawriter] ADD MEMBER [id-api-ab12]",
            ],
        )

    def test_unsafe_names_unknown_roles_and_missing_roles_are_refused(self):
        for spec in ("a];DROP TABLE x;--:db_owner", "name:sysadmin", "name", "name:"):
            with self.assertRaises(CommandError):
                statements(spec)

    def test_the_command_runs_every_statement_on_the_connection(self):
        cursor = mock.MagicMock()
        with mock.patch("exams.management.commands.ensure_sql_users.connection") as connection:
            connection.cursor.return_value.__enter__.return_value = cursor
            out = StringIO()
            call_command("ensure_sql_users", "one:db_datareader", "two:db_datawriter", stdout=out)
        self.assertEqual(cursor.execute.call_count, 4)
        self.assertIn("2 database users", out.getvalue())
