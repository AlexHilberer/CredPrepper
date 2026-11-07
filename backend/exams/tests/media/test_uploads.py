from django.core.files.uploadedfile import SimpleUploadedFile

from exams.tests.support import StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class UploadTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.make_user("tester"))

    def upload(self, content, name="picture.png"):
        return self.client.post("/api/uploads/", {"image": SimpleUploadedFile(name, content)})

    def test_image_is_stored_under_a_random_name_and_served(self):
        response = self.upload(PNG, name="../../evil.png")
        self.assertEqual(response.status_code, 201)
        url = response.json()["url"]
        self.assertRegex(url, r"^/api/uploads/questions/[0-9a-f]{32}\.png$")
        self.assertEqual(b"".join(self.client.get(url).streaming_content), PNG)

    def test_extension_comes_from_the_content(self):
        self.assertTrue(
            self.upload(b"\xff\xd8\xff\xe0" + b"\x00" * 16, name="photo.png").json()["url"].endswith(".jpg")
        )
        self.assertTrue(self.upload(b"RIFF\x00\x00\x00\x00WEBPVP8 ", name="a.gif").json()["url"].endswith(".webp"))

    def test_non_images_are_rejected(self):
        for content in [b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", b"hello", b""]:
            self.assertEqual(self.upload(content, name="x.png").status_code, 400)

    def test_large_files_are_rejected(self):
        self.assertEqual(self.upload(PNG + b"\x00" * (5 * 1024 * 1024)).status_code, 400)

    def test_missing_file_is_rejected(self):
        self.assertEqual(self.client.post("/api/uploads/", {}).status_code, 400)

    def test_anonymous_users_cannot_upload(self):
        self.logout()
        self.assertEqual(self.upload(PNG).status_code, 403)
