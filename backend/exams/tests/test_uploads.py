from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class UploadTests(TestCase):
    def setUp(self):
        upload_dir = TemporaryDirectory()
        self.addCleanup(upload_dir.cleanup)
        storages = {**settings.STORAGES, "default": {**settings.STORAGES["default"], "OPTIONS": {"location": upload_dir.name, "base_url": "/uploads/"}}}
        overrides = override_settings(UPLOAD_ROOT=upload_dir.name, STORAGES=storages)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.client.force_login(get_user_model().objects.create_user("tester"))

    def upload(self, content, name="picture.png"):
        return self.client.post("/api/uploads/", {"image": SimpleUploadedFile(name, content)})

    def test_image_is_stored_under_a_random_name_and_served(self):
        response = self.upload(PNG, name="../../evil.png")
        self.assertEqual(response.status_code, 201)
        url = response.json()["url"]
        self.assertRegex(url, r"^/uploads/questions/[0-9a-f]{32}\.png$")
        self.assertEqual(b"".join(self.client.get(url).streaming_content), PNG)

    def test_extension_comes_from_the_content(self):
        self.assertTrue(self.upload(b"\xff\xd8\xff\xe0" + b"\x00" * 16, name="photo.png").json()["url"].endswith(".jpg"))
        self.assertTrue(self.upload(b"RIFF\x00\x00\x00\x00WEBPVP8 ", name="a.gif").json()["url"].endswith(".webp"))

    def test_non_images_are_rejected(self):
        for content in [b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", b"hello", b""]:
            self.assertEqual(self.upload(content, name="x.png").status_code, 400)

    def test_large_files_are_rejected(self):
        self.assertEqual(self.upload(PNG + b"\x00" * (5 * 1024 * 1024)).status_code, 400)

    def test_missing_file_is_rejected(self):
        self.assertEqual(self.client.post("/api/uploads/", {}).status_code, 400)

    def test_anonymous_users_cannot_upload(self):
        self.client.logout()
        self.assertEqual(self.upload(PNG).status_code, 403)
