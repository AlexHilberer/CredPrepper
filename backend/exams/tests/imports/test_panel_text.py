from types import SimpleNamespace

from django.test import SimpleTestCase

from exams.imports.matching.panel_text import panel_text, panel_words, words_of


class PanelTextTests(SimpleTestCase):
    def test_markdown_wins_over_html_for_a_dict_and_a_record(self):
        self.assertEqual(panel_text({"markdown": "m", "html": "h"}), "m")
        self.assertEqual(panel_text(SimpleNamespace(markdown="", html="h")), "h")

    def test_nothing_is_empty(self):
        self.assertEqual((panel_text(None), panel_text({})), ("", ""))
        self.assertEqual(panel_words(None), words_of(""))

    def test_words_ignore_case_and_markup(self):
        self.assertEqual(panel_words({"html": "<p>Hello World</p>"}), words_of("hello world"))
