from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

CREDENTIALS = {
    "DJANGO_SUPERUSER_USERNAME": "admin",
    "DJANGO_SUPERUSER_PASSWORD": "admin-password",
    "TEST_USER_USERNAME": "tester",
    "TEST_USER_PASSWORD": "tester-password",
    "TEST_USER_ROLE": "admin",
}


class EnsureUsersTests(TestCase):
    def run_command(self, environment):
        with mock.patch.dict("os.environ", environment, clear=True):
            call_command("ensure_users", stdout=StringIO())

    def test_creates_admin_and_test_user_from_environment(self):
        self.run_command(CREDENTIALS)
        admin = get_user_model().objects.get(username="admin")
        tester = get_user_model().objects.get(username="tester")
        self.assertTrue(admin.is_superuser and admin.is_staff and admin.check_password("admin-password"))
        self.assertFalse(tester.is_superuser or tester.is_staff)
        self.assertTrue(tester.check_password("tester-password"))
        self.assertEqual(tester.profile.role, "admin")

    def test_updates_passwords_when_environment_changes(self):
        self.run_command(CREDENTIALS)
        self.run_command({**CREDENTIALS, "TEST_USER_PASSWORD": "new-password"})
        self.assertEqual(get_user_model().objects.count(), 2)
        self.assertTrue(get_user_model().objects.get(username="tester").check_password("new-password"))

    def test_skips_users_without_credentials(self):
        self.run_command({"DJANGO_SUPERUSER_USERNAME": "admin", "TEST_USER_USERNAME": "tester", "TEST_USER_PASSWORD": "tester-password"})
        self.assertEqual(list(get_user_model().objects.values_list("username", flat=True)), ["tester"])
