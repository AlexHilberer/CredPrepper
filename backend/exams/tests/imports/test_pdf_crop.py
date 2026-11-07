import io
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image, ImageDraw

from exams.imports.pdf import build as pdf_build


def page_with(shapes, size=(700, 1000)):
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    for box, color in shapes:
        draw.rectangle(box, fill=color)
    return image


def cropped(image, figure):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    with mock.patch.object(pdf_build.files, "get", return_value=buffer.getvalue()):
        return Image.open(io.BytesIO(pdf_build.crop("job", figure)[0]))


class CropTests(SimpleTestCase):
    def test_a_figure_larger_than_its_box_is_cropped_whole(self):
        page = page_with([((100, 300, 500, 600), "black")])
        result = cropped(page, {"page": 1, "box": [0.2, 0.4, 0.6, 0.5], "role": "exhibit"})
        self.assertGreaterEqual(result.size[0], 400)
        self.assertGreaterEqual(result.size[1], 300)

    def test_the_crop_stops_at_a_gap_so_text_above_is_left_out(self):
        page = page_with([((100, 300, 500, 600), "black"), ((100, 200, 500, 230), "black")])
        result = cropped(page, {"page": 1, "box": [0.14, 0.3, 0.72, 0.6], "role": "exhibit"})
        self.assertLess(result.size[1], 300 + 0.12 * 1000 + 60)
        self.assertNotEqual(result.getpixel((result.size[0] // 2, 2)), (0, 0, 0))

    def test_a_good_box_gets_just_its_margin(self):
        page = page_with([((200, 300, 400, 500), "black")])
        result = cropped(page, {"page": 1, "box": [200 / 700, 0.3, 400 / 700, 0.5], "role": "exhibit"})
        self.assertLess(result.size[0], 200 + 2 * 0.03 * 700 + 6)
        self.assertLess(result.size[1], 200 + 2 * 0.025 * 1000 + 6)

    def test_a_useless_box_gives_the_whole_page(self):
        page = page_with([((100, 300, 500, 600), "black")])
        self.assertEqual(cropped(page, {"page": 1, "box": [0.5, 0.5, 0.5, 0.5], "role": "exhibit"}).size, (700, 1000))

    def test_the_growth_is_limited(self):
        page = page_with([((0, 0, 700, 1000), "black")])
        result = cropped(page, {"page": 1, "box": [0.4, 0.4, 0.5, 0.5], "role": "exhibit"})
        self.assertLess(result.size[0], 700)


class WideCropTests(SimpleTestCase):
    def cut(self, figure, shapes=((100, 300, 500, 600), "black")):
        page = page_with([shapes])
        buffer = io.BytesIO()
        page.save(buffer, "JPEG", quality=95)
        with mock.patch.object(pdf_build.files, "get", return_value=buffer.getvalue()):
            return pdf_build.crop("job", figure)

    def test_a_roomier_picture_is_kept_with_the_place_of_the_figure_in_it(self):
        data, wide = self.cut({"page": 1, "box": [0.2, 0.4, 0.6, 0.5], "role": "exhibit"})
        crop_size = Image.open(io.BytesIO(data)).size
        wide_image, (x, y, width, height) = Image.open(io.BytesIO(wide[0])), wide[1]
        self.assertGreater(wide_image.size[0], crop_size[0])
        self.assertGreater(wide_image.size[1], crop_size[1])
        self.assertEqual((width, height), crop_size)
        self.assertLessEqual(x + width, wide_image.size[0])
        self.assertLessEqual(y + height, wide_image.size[1])

    def test_a_figure_without_a_usable_box_has_no_wider_picture(self):
        _, wide = self.cut({"page": 1, "box": [0, 0, 0, 0], "role": "exhibit"})
        self.assertIsNone(wide)
