import os
import tempfile
from unittest import mock

from django.test import SimpleTestCase

from exams.bulk_import import pdf_prepare

from .pdf_samples import make_pdf

LONG = "Question 1 which service should you use to store unstructured data such as images and backups in the cloud " * 3


class PdfPrepareTests(SimpleTestCase):
    def pdf(self, pages):
        handle = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        handle.write(make_pdf(pages))
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_the_page_count_and_text_layer_are_read(self):
        path = self.pdf([LONG, "", LONG])
        self.assertEqual(pdf_prepare.page_count(path), 3)
        self.assertIn("unstructured data", pdf_prepare.page_text(path, 1))
        self.assertEqual([pdf_prepare.mode_of(pdf_prepare.page_text(path, page)) for page in (1, 2, 3)], ["text", "scan", "text"])

    def test_a_page_is_rendered_as_a_jpeg_of_the_given_width(self):
        path = self.pdf([LONG])
        with tempfile.TemporaryDirectory() as directory:
            image = pdf_prepare.render_page(path, 1, directory, width=300)
            data = open(image, "rb").read()
        self.assertTrue(data.startswith(b"\xff\xd8\xff"))

    def test_a_broken_file_is_a_clear_error(self):
        handle = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        handle.write(b"%PDF-1.4 definitely not a pdf")
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        with self.assertRaises(pdf_prepare.PdfError):
            pdf_prepare.page_count(handle.name)

    def test_too_many_pages_are_refused(self):
        with mock.patch.object(pdf_prepare, "MAX_PAGES", 2), self.assertRaises(pdf_prepare.PdfError) as error:
            pdf_prepare.page_count(self.pdf([LONG, LONG, LONG]))
        self.assertIn("limit", str(error.exception))

    def test_unusually_shaped_pages_are_refused(self):
        sizes = b"Page    1 size: 595.28 x 841.89 pts (A4)\nPage    2 size: 1 x 100000 pts\n"
        with mock.patch.object(pdf_prepare, "tool", return_value=sizes), self.assertRaises(pdf_prepare.PdfError):
            pdf_prepare.check_page_sizes("x.pdf", 2)
        with mock.patch.object(pdf_prepare, "tool", return_value=b"Page    1 size: 595.28 x 841.89 pts (A4)\n"):
            pdf_prepare.check_page_sizes("x.pdf", 1)

    def test_windows_of_seven_pages_overlap_by_two_and_cover_everything(self):
        self.assertEqual(pdf_prepare.plan_windows(25), [(1, 7), (6, 12), (11, 17), (16, 22), (21, 25)])
        self.assertEqual(pdf_prepare.plan_windows(7), [(1, 7)])
        self.assertEqual(pdf_prepare.plan_windows(1), [(1, 1)])
        covered = {page for first, last in pdf_prepare.plan_windows(899) for page in range(first, last + 1)}
        self.assertEqual(covered, set(range(1, 900)))
        windows = pdf_prepare.plan_windows(899)
        self.assertTrue(all(windows[index + 1][0] == windows[index][1] - 1 for index in range(len(windows) - 1)))
