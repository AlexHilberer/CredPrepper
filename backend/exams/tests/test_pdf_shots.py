from django.test import SimpleTestCase

from exams.bulk_import import pdf_shots
from exams.bulk_import.pdf_build import problems_of


class WorkedExampleTests(SimpleTestCase):
    def shots(self):
        return pdf_shots.library()

    def test_every_type_the_question_bank_has_is_covered_including_a_counter_example(self):
        types = {answer["type"] for _, _, answer in self.shots()}
        self.assertEqual(types, {"multiple_choice", "dropdown", "drag_drop", "statements", "answer_reveal"})
        tags = {tag for shot_tags, _, _ in self.shots() for tag in shot_tags}
        self.assertTrue({"code", "prose", "ordering", "diagram", "answer_area", "context", "negative"} <= tags)
        for kind in ("dropdown", "drag_drop", "statements"):
            self.assertGreaterEqual(sum(kind in shot_tags for shot_tags, _, _ in self.shots()), 2 if kind != "drag_drop" else 2, kind)

    def test_every_example_answer_passes_the_validators_it_teaches(self):
        for _, _, answer in self.shots():
            self.assertEqual(problems_of(answer), {}, answer["stem"][:60])

    def test_the_pictures_to_keep_exist_and_belong_to_the_question(self):
        for _, parts, answer in self.shots():
            images = [part for part in parts if part["type"] == "image_url"]
            self.assertGreaterEqual(len(images), 1)
            self.assertTrue(all(image["image_url"]["url"].startswith("data:image/jpeg;base64,") for image in images))
            self.assertTrue(all(1 <= number <= len(images) for number in answer["keep_images"]))
            labels = [part["text"] for part in parts if part["type"] == "text" and part["text"].startswith("Image ")]
            self.assertEqual([label.split()[1] for label in labels], [str(index) for index in range(1, len(images) + 1)])

    def test_answer_area_examples_keep_nothing_and_context_examples_keep_their_picture(self):
        for tags, _, answer in self.shots():
            if "answer_area" in tags:
                self.assertEqual(answer["keep_images"], [], answer["stem"][:40])
            if "context" in tags:
                self.assertEqual(answer["keep_images"], [1], answer["stem"][:40])

    def test_the_counter_example_stays_reveal_only_with_the_answer_in_words(self):
        (negative,) = [answer for tags, _, answer in self.shots() if "negative" in tags]
        self.assertEqual(negative["type"], "answer_reveal")
        self.assertTrue(negative["answer_text"].strip() and "![" not in negative["answer_text"])
        self.assertEqual(negative["keep_images"], [1])

    def test_a_known_type_gets_its_own_examples_and_the_counter_example_only(self):
        examples = pdf_shots.worked_examples("dropdown")
        self.assertTrue(examples)
        self.assertTrue(all(answer["type"] in ("dropdown", "answer_reveal") for _, answer in examples))
        self.assertGreater(len(pdf_shots.worked_examples()), len(examples))
        self.assertTrue(any(answer["type"] == "answer_reveal" for _, answer in examples))

    def test_the_library_is_read_once(self):
        self.assertIs(pdf_shots.library(), pdf_shots.library())
