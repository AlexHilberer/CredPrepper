from django.test import SimpleTestCase

from exams.ai.links import link_location
from exams.ai.repair import repair_request
from exams.assistants.history import is_chat_turn


class LinkAndRepairTests(SimpleTestCase):
    def test_links_map_to_their_containers(self):
        self.assertEqual(link_location("/api/media/a.png"), ("media", "a.png"))
        self.assertEqual(link_location("/api/uploads/questions/a.png"), ("uploads", "questions/a.png"))
        self.assertEqual(link_location("/api/imports/j1/images/a.png"), ("imports", "j1/images/a.png"))
        self.assertIsNone(link_location("https://example.com/a.png"))

    def test_the_repair_request_names_the_answer_and_the_problems(self):
        text = repair_request({"a": 1}, {"stem": "empty"})
        self.assertIn('{"a": 1}', text)
        self.assertIn('{"stem": "empty"}', text)
        self.assertTrue(text.endswith("keep everything else."))

    def test_only_text_turns_of_the_two_roles_count(self):
        self.assertTrue(is_chat_turn({"role": "user", "content": "hi"}))
        for item in ({"role": "system", "content": "x"}, {"role": "user", "content": 3}, "text"):
            self.assertFalse(is_chat_turn(item))
