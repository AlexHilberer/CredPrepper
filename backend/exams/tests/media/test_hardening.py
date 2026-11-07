import os
import subprocess
import sys

from django.test import SimpleTestCase

from exams.media.blobs import is_safe_path
from exams.store import files
from exams.tests.support import StorageTestCase


class BlobPathTests(StorageTestCase):
    def test_only_plain_relative_paths_reach_storage(self):
        for path in ("a/b.png", "microsoft/demo-100/images/q1.png"):
            self.assertTrue(is_safe_path(path), path)
        for path in ("", "../x", "a/../b", "/a", "a//b", "a/", "a\\b", "a/\x00b", "a/\nb", "a/\x7f"):
            self.assertFalse(is_safe_path(path), repr(path))

    def test_unsafe_urls_are_a_404_without_touching_storage(self):
        self.login(self.make_user("reader"))
        files.put("uploads", "ok.png", b"x", "image/png")
        self.assertEqual(self.client.get("/api/uploads/ok.png").status_code, 200)
        for url in (
            "/api/uploads/a/../ok.png",
            "/api/media//x.png",
            "/api/uploads/a%5Cb.png",
            "/api/uploads/a%00b.png",
            "/api/media/%2e%2e/x",
        ):
            self.assertEqual(self.client.get(url).status_code, 404, url)


class SettingsTests(SimpleTestCase):
    def run_settings(self, **env):
        base = {"PATH": os.environ["PATH"], "STORAGE_CONNECTION_STRING": "x"}
        return subprocess.run(
            [sys.executable, "-c", "import config.settings as s; print(s.DEBUG)"],
            env={**base, **env},
            capture_output=True,
            text=True,
        )

    def test_debug_is_off_by_default_and_a_secret_is_required(self):
        self.assertNotEqual(self.run_settings().returncode, 0)
        done = self.run_settings(DJANGO_SECRET_KEY="k")
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "False"))
        self.assertEqual(self.run_settings(DJANGO_SECRET_KEY="k", DEBUG="1").stdout.strip(), "True")


class PersonVisibilityTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.add_question("demo-100", 10, created_by="author", verified_by="keeper", status="Verified")

    def fields(self, user):
        self.logout()
        self.login(user)
        data = self.client.get("/api/questions/demo-100.10/").json()
        return data["created_by"], data["verified_by"]

    def test_names_are_shown_to_maintainers_and_the_author_only(self):
        self.assertEqual(self.fields(self.make_user("reader")), (None, None))
        self.assertEqual(self.fields(self.make_user("author")), ("author", "keeper"))
        self.assertEqual(
            self.fields(self.make_user("keeper", "maintainer", maintained=["demo-100"])), ("author", "keeper")
        )
        self.assertEqual(self.fields(self.make_user("other", "maintainer", maintained=["x"])), (None, None))
        self.assertEqual(self.fields(self.make_user("boss", "admin")), ("author", "keeper"))
