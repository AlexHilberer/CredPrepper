import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from exams.models import Profile

USERS = [
    ("DJANGO_SUPERUSER_USERNAME", "DJANGO_SUPERUSER_PASSWORD", True),
    ("TEST_USER_USERNAME", "TEST_USER_PASSWORD", False),
]


class Command(BaseCommand):
    help = "Create or update the admin and test users from credentials in the environment"

    def handle(self, **options):
        for username_variable, password_variable, is_admin in USERS:
            username = os.environ.get(username_variable)
            password = os.environ.get(password_variable)
            if not username or not password:
                self.stdout.write(f"{username_variable} or {password_variable} not set, skipping")
                continue
            user, is_created = get_user_model().objects.get_or_create(username=username)
            user.is_staff = user.is_superuser = is_admin
            user.set_password(password)
            user.save()
            role = Profile.Role.ADMIN if is_admin else os.environ.get("TEST_USER_ROLE", Profile.Role.USER)
            Profile.objects.update_or_create(user=user, defaults={"role": role})
            self.stdout.write(f"{'Created' if is_created else 'Updated'} {'admin' if is_admin else 'user'} {username!r}")
