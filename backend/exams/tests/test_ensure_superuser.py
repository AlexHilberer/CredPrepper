from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

CREDENTIALS = {"DJANGO_SUPERUSER_USERNAME": "admin", "DJANGO_SUPERUSER_PASSWORD": "first-password"}


class EnsureSuperuserTests(TestCase):
    def run_command(self, environment):
        with mock.patch.dict("os.environ", environment, clear=True):
            call_command("ensure_superuser", stdout=StringIO())

    def test_creates_superuser_from_environment(self):
        self.run_command(CREDENTIALS)
        user = get_user_model().objects.get(username="admin")
        self.assertTrue(user.is_superuser and user.is_staff)
        self.assertTrue(user.check_password("first-password"))

    def test_updates_password_when_environment_changes(self):
        self.run_command(CREDENTIALS)
        self.run_command({**CREDENTIALS, "DJANGO_SUPERUSER_PASSWORD": "second-password"})
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertTrue(get_user_model().objects.get(username="admin").check_password("second-password"))

    def test_skips_when_credentials_are_missing(self):
        self.run_command({"DJANGO_SUPERUSER_USERNAME": "admin"})
        self.assertFalse(get_user_model().objects.exists())
