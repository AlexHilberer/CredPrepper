from django.core.files.uploadedfile import SimpleUploadedFile

from exams.store import files, imports
from exams.store.import_files import wide_blob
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


class CropSourceTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.make_user("tester"))

    def upload(self, **extra):
        return self.client.post("/api/uploads/", {"image": SimpleUploadedFile("c.png", PNG), **extra})

    def test_a_crop_remembers_its_original_and_box(self):
        url = self.upload(original="/api/media/microsoft/az-900/images/q1.jpg", box="10,20,300,200").json()["url"]
        source = self.client.get("/api/crop-source/", {"url": url}).json()
        self.assertEqual(source, {"original": "/api/media/microsoft/az-900/images/q1.jpg", "box": [10, 20, 300, 200]})

    def test_a_plain_upload_has_no_source(self):
        url = self.upload().json()["url"]
        self.assertEqual(self.client.get("/api/crop-source/", {"url": url}).json(), {})

    def test_odd_crop_data_is_refused(self):
        for extra in [
            {"original": "https://evil.example/x.png", "box": "1,2,3,4"},
            {"original": "/api/uploads/../x.png", "box": "1,2,3,4"},
            {"original": "/api/uploads/questions/a.png", "box": "1,2,3"},
            {"original": "/api/uploads/questions/a.png", "box": "1,2,x,4"},
            {"original": "/api/uploads/questions/a.png", "box": "1,2,3,-4"},
            {"box": "1,2,3,4"},
        ]:
            self.assertEqual(self.upload(**extra).status_code, 400, extra)

    def test_other_links_give_nothing(self):
        for link in ["", "/api/media/a/b.png", "/api/uploads/../x", "/api/uploads/questions/x.crop.json"]:
            self.assertEqual(self.client.get("/api/crop-source/", {"url": link}).json(), {}, link)

    def test_anonymous_users_get_nothing(self):
        self.logout()
        self.assertEqual(self.client.get("/api/crop-source/").status_code, 403)


class StagedPictureCropTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user("tester")
        self.login(self.user)
        imports.create_job(imports.ImportJob(id="abc123", user="tester", kind="pdf", exam="x", status="review"))
        files.put("imports", "abc123/images/aa11.jpg", PNG, "image/jpeg")
        files.put("imports", "abc123/images/bb22.jpg", PNG + b"1", "image/jpeg")
        files.put(
            "imports",
            wide_blob("abc123", "aa11.jpg"),
            b'{"image": "bb22.jpg", "box": [5, 6, 70, 80]}',
            "application/json",
        )

    def test_a_staged_figure_knows_its_roomier_picture(self):
        source = self.client.get("/api/crop-source/", {"url": "/api/imports/abc123/images/aa11.jpg"}).json()
        self.assertEqual(source, {"original": "/api/imports/abc123/images/bb22.jpg", "box": [5, 6, 70, 80]})

    def test_cropping_a_staged_picture_keeps_a_permanent_copy_of_its_original(self):
        response = self.client.post(
            "/api/uploads/",
            {
                "image": SimpleUploadedFile("c.png", PNG),
                "original": "/api/imports/abc123/images/bb22.jpg",
                "box": "1,2,3,4",
            },
        )
        url = response.json()["url"]
        source = self.client.get("/api/crop-source/", {"url": url}).json()
        self.assertRegex(source["original"], r"^/api/uploads/questions/[0-9a-f]{32}\.jpg$")
        self.assertEqual(files.get("uploads", source["original"].split("/api/uploads/")[1]), PNG + b"1")

    def test_other_peoples_staged_pictures_are_not_available(self):
        self.login(self.make_user("other"))
        self.assertEqual(
            self.client.get("/api/crop-source/", {"url": "/api/imports/abc123/images/aa11.jpg"}).json(), {}
        )
        response = self.client.post(
            "/api/uploads/",
            {
                "image": SimpleUploadedFile("c.png", PNG),
                "original": "/api/imports/abc123/images/bb22.jpg",
                "box": "1,2,3,4",
            },
        )
        self.assertEqual(response.status_code, 400)
