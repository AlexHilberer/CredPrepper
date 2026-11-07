import base64
import io
import json
import zipfile
from pathlib import Path

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from exams.imports.formats import archive, images, json_format

EXAMPLE = Path(json_format.__file__).with_name("example_v1.json")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20
EXAMPLE_IMAGES = [
    "images/q3-policy.png",
    "images/q4-policy.png",
    "images/q6-alert.png",
    "images/q10-exhibit.jpg",
    "images/q10-answer.jpg",
]


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as handle:
        for name, content in files.items():
            handle.writestr(name, content)
    return buffer.getvalue()


def example_zip(prefix=""):
    files = {f"{prefix}exam.json": EXAMPLE.read_text()}
    files.update(
        {f"{prefix}{name}": (PNG if name.endswith(".png") else JPEG) + name.encode() for name in EXAMPLE_IMAGES}
    )
    return make_zip(files)


class ArchiveTests(SimpleTestCase):
    def test_plain_json_has_no_images(self):
        document, files = archive.read_upload(EXAMPLE.read_bytes())
        self.assertEqual(document["exam"]["code"], "DP-700")
        self.assertEqual(files, {})

    def test_a_zip_yields_the_document_and_its_images(self):
        document, files = archive.read_upload(example_zip())
        self.assertEqual(document["format"], json_format.FORMAT)
        self.assertEqual(sorted(files), sorted(EXAMPLE_IMAGES))

    def test_a_single_top_folder_is_ignored(self):
        _, files = archive.read_upload(example_zip("dp700/"))
        self.assertIn("images/q3-policy.png", files)

    def test_unsafe_paths_and_odd_zips_are_refused(self):
        bad = {
            "traversal": make_zip({"../evil.json": "{}"}),
            "absolute": make_zip({"/etc/x.json": "{}"}),
            "backslash": make_zip({"a\\b.json": "{}"}),
            "two documents": make_zip({"a.json": "{}", "b.json": "{}"}),
            "no document": make_zip({"images/a.png": PNG}),
            "damaged": b"PK\x03\x04 not a zip",
            "not json": b"{oops",
        }
        for label, data in bad.items():
            with self.subTest(label), self.assertRaises(ValidationError):
                archive.read_upload(data)

    def test_the_example_zip_offered_for_download_is_readable(self):
        path = Path(__file__).resolve().parents[3] / "frontend" / "public" / "certprepper-questions-example.zip"
        if not path.exists():
            self.skipTest("the frontend folder is not part of this image")
        document, files = archive.read_upload(str(path))
        self.assertEqual((len(document["questions"]), len(files)), (15, 5))

    def test_an_oversized_image_is_refused(self):
        with self.assertRaises(ValidationError):
            archive.read_upload(
                make_zip({"a.json": "{}", "images/big.png": PNG + b"\x00" * (archive.MAX_IMAGE_BYTES + 1)})
            )


class ImageTests(SimpleTestCase):
    base = "/api/imports/job1/images/"

    def rewrite(self, text, files=None):
        found = {}
        return images.rewrite(text, files or {"images/a.png": PNG}, self.base, found), found

    def test_a_relative_link_becomes_a_served_link_and_the_file_is_staged(self):
        text, found = self.rewrite("see ![Exhibit](images/a.png) here")
        (name,) = found
        self.assertEqual(text, f"see ![Exhibit]({self.base}{name}) here")
        self.assertTrue(name.endswith(".png"))

    def test_the_same_image_is_staged_once_and_nested_values_are_rewritten(self):
        value = {"stem": "![](images/a.png)", "payload": {"choices": [{"text": "![](./images/a.png)"}]}}
        rewritten, found = self.rewrite(value)
        self.assertEqual(len(found), 1)
        self.assertNotIn("images/a.png", json.dumps(rewritten))

    def test_a_data_uri_is_decoded_and_checked(self):
        uri = "data:image/png;base64," + base64.b64encode(PNG).decode()
        _, found = self.rewrite(f"![x]({uri})")
        self.assertEqual(list(found.values()), [PNG])
        with self.assertRaises(images.ImageProblem):
            self.rewrite("![x](data:image/png;base64,@@@)")

    def test_remote_missing_traversing_and_fake_images_are_problems(self):
        for link in (
            "https://example.com/a.png",
            "//example.com/a.png",
            "images/missing.png",
            "../secret.png",
            "/images/a.png",
            "file:///etc/passwd",
        ):
            with self.subTest(link), self.assertRaises(images.ImageProblem):
                self.rewrite(f"![x]({link})")
        with self.assertRaises(images.ImageProblem):
            self.rewrite("![x](images/a.png)", {"images/a.png": b"<svg onload=alert(1)>"})

    def test_a_bad_image_only_marks_its_own_question(self):
        raw = [{"stem": "![](images/a.png)"}, {"stem": "![](https://example.com/x.png)"}, {"stem": "no image"}]
        questions, _, found, problems = images.rewrite_all(raw, {}, {"images/a.png": PNG}, self.base)
        self.assertEqual(list(problems), [1])
        self.assertEqual(questions[1], raw[1])
        self.assertEqual(len(found), 1)

    def test_a_bad_panel_image_marks_the_questions_in_that_panel(self):
        panels = {"cs": {"kind": "case_study", "title": "T", "markdown": "![](images/missing.png)"}}
        _, _, _, problems = images.rewrite_all([{"panel": "cs"}, {"stem": "x"}], panels, {}, self.base)
        self.assertEqual(list(problems), [0])

    def test_the_example_zip_resolves_every_image_link(self):
        document, files = archive.read_upload(example_zip())
        _, panels, _, raw = json_format.read_document(document)
        _, _, found, problems = images.rewrite_all(raw, panels, files, self.base)
        self.assertEqual(problems, {})
        self.assertEqual(len(found), len(EXAMPLE_IMAGES))
        self.assertNotIn("(images/", json.dumps(images.rewrite_all(raw, panels, files, self.base)[0]))
