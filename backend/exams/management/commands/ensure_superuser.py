import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the admin user from DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD"

    def handle(self, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if not username or not password:
            self.stdout.write("DJANGO_SUPERUSER_USERNAME or DJANGO_SUPERUSER_PASSWORD not set, skipping admin user")
            return
        user, is_created = get_user_model().objects.get_or_create(username=username)
        user.email = os.environ.get("DJANGO_SUPERUSER_EMAIL", user.email)
        user.is_staff = user.is_superuser = True
        user.set_password(password)
        user.save()
        self.stdout.write(f"{'Created' if is_created else 'Updated'} admin user {username!r}")
