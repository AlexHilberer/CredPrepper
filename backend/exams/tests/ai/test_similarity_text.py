from django.test import SimpleTestCase

from exams.ai.similarity_text import similarity_text, text_hash


def choices(*texts):
    return {"choices": [{"label": "A", "text": text} for text in texts]}


class SimilarityTextTests(SimpleTestCase):
    def test_special_characters_markdown_and_line_breaks_become_single_spaces(self):
        text = similarity_text("multiple_choice", "**Which** `az vm`\n\n# create -- (a_b)?", "", {})
        self.assertEqual(text, "which az vm create a b")

    def test_images_html_and_urls_are_removed(self):
        stem = "See ![chart](/api/media/x/y.png) <b>this</b> at https://example.com/a?b=1 and www.test.org now"
        self.assertEqual(similarity_text("multiple_choice", stem, "", {}), "see this at and now")

    def test_letters_of_any_language_and_digits_are_kept(self):
        self.assertEqual(
            similarity_text("multiple_choice", "Größe über 42 日本語 Привет", "", {}), "größe über 42 日本語 привет"
        )

    def test_the_order_of_answers_does_not_matter(self):
        first = similarity_text("multiple_choice", "Q", "", choices("Beta", "Alpha"))
        second = similarity_text("multiple_choice", "Q", "", choices("Alpha", "Beta"))
        self.assertEqual(first, second)
        blanks = lambda options: {"blanks": [{"id": "x", "label": "Pick", "options": options, "answer": "a"}]}
        self.assertEqual(
            similarity_text("dropdown", "Q", "", blanks(["b", "a"])),
            similarity_text("dropdown", "Q", "", blanks(["a", "b"])),
        )
        self.assertEqual(
            similarity_text("drag_drop", "Q", "", {"items": ["z", "y"]}),
            similarity_text("drag_drop", "Q", "", {"items": ["y", "z"]}),
        )

    def test_every_answer_part_is_included(self):
        payload = {
            "statements": [{"text": "stmt one", "answer": "Yes"}],
            "blanks": [{"id": "b", "label": "blank label", "options": ["opt1"], "answer": "opt1"}],
            "items": ["item one"],
            "slots": [{"id": "s", "label": "slot label", "answer": "item one"}],
            "template": "az {{b}} create",
        }
        text = similarity_text("dropdown", "stem", "", payload)
        for part in ("stem", "stmt one", "blank label", "opt1", "item one", "slot label", "az b create"):
            self.assertIn(part, text)

    def test_the_answer_text_counts_only_for_reveal_questions(self):
        self.assertIn("boot diagnostics", similarity_text("answer_reveal", "Q", "Boot diagnostics", {}))
        self.assertNotIn("boot", similarity_text("multiple_choice", "Q", "Boot diagnostics", {}))

    def test_missing_or_malformed_payload_keys_are_tolerated(self):
        self.assertEqual(similarity_text("dropdown", "Q", "", {"choices": "x", "blanks": [1, {"options": None}]}), "q")
        self.assertEqual(similarity_text("dropdown", "Q", "", None), "q")

    def test_the_text_is_capped(self):
        self.assertEqual(len(similarity_text("multiple_choice", "word " * 5000, "", {})), 6000)

    def test_the_hash_depends_on_model_and_text(self):
        self.assertEqual(text_hash("a", "m"), text_hash("a", "m"))
        self.assertNotEqual(text_hash("a", "m"), text_hash("a", "n"))
        self.assertNotEqual(text_hash("a", "m"), text_hash("b", "m"))
