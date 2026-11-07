import json
from pathlib import Path

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from exams.imports.formats import json_format

EXAMPLE = Path(json_format.__file__).with_name("example_v1.json")


def areas_of(names):
    return [{"id": position, "name": name} for position, name in enumerate(names, 1)]


class JsonFormatTests(SimpleTestCase):
    def setUp(self):
        self.document = json.loads(EXAMPLE.read_text())
        self.meta, self.panels, self.area_names, self.raw = json_format.read_document(self.document)
        self.areas = areas_of(self.area_names)

    def translate(self, raw=None):
        return json_format.translate(self.raw if raw is None else raw, self.areas, self.panels)

    def test_the_example_covers_every_type_and_every_question_is_valid(self):
        candidates = self.translate()
        self.assertEqual([c.errors for c in candidates if c.errors], [])
        self.assertEqual(
            {c.cleaned["type"] for c in candidates},
            {"multiple_choice", "dropdown", "drag_drop", "statements", "answer_reveal"},
        )
        self.assertEqual({c.cleaned["payload"].get("templateMode") for c in candidates} - {None}, {"", "code", "prose"})

    def test_the_example_reads_the_exam_and_panels(self):
        self.assertEqual(self.meta["code"], "DP-700")
        self.assertEqual({panel["kind"] for panel in self.panels.values()}, {"case_study", "scenario"})
        self.assertTrue(any(c.retired for c in self.translate()))

    def test_questions_in_a_panel_carry_it(self):
        panelled = [c for c in self.translate() if c.panel_key]
        self.assertEqual({c.panel_key for c in panelled}, set(self.panels))
        self.assertTrue(all(c.cleaned["new_panel"]["title"] for c in panelled))

    def test_missing_ids_and_labels_are_assigned(self):
        raw = {
            "type": "dropdown",
            "area": "Ingest and transform data",
            "stem": "Pick",
            "payload": {
                "blanks": [
                    {"label": "A", "options": ["x", "y"], "answer": "x"},
                    {"label": "B", "options": ["p", "q"], "answer": "q"},
                ]
            },
        }
        (candidate,) = self.translate([raw])
        self.assertEqual([blank["id"] for blank in candidate.cleaned["payload"]["blanks"]], ["blank1", "blank2"])

    def test_choices_get_labels_even_when_the_question_is_invalid(self):
        raw = {
            "type": "multiple_choice",
            "area": self.area_names[0],
            "stem": "Q",
            "payload": {"choices": [{"text": "a"}, {"text": "b"}], "answers": ["Z"]},
        }
        (candidate,) = self.translate([raw])
        self.assertIn("payload.answers", candidate.errors)
        self.assertEqual([choice["label"] for choice in candidate.data["payload"]["choices"]], ["A", "B"])

    def test_an_unknown_area_is_reported_by_name(self):
        raw = dict(self.raw[0], area="Made up")
        (candidate,) = self.translate([raw])
        self.assertIn("Made up", candidate.errors["area_id"])

    def test_problems_are_listed_by_path_and_do_not_stop_other_questions(self):
        broken = {
            "type": "multiple_choice",
            "area": self.area_names[0],
            "stem": "Q",
            "payload": {"choices": [{"text": "a"}, {"text": "b"}], "answers": ["C"]},
        }
        bad, good = self.translate([broken, self.raw[0]])
        self.assertIn("payload.answers", bad.errors)
        self.assertEqual(good.errors, {})

    def test_an_unknown_panel_and_a_non_object_are_problems_of_that_question(self):
        unknown, not_an_object = self.translate([dict(self.raw[0], panel="nope"), "text"])
        self.assertIn("panel", unknown.errors)
        self.assertEqual(not_an_object.errors, {"question": "Must be an object."})

    def test_the_legacy_bank_keys_are_accepted(self):
        legacy = {
            "number": 3,
            "status": "Verified",
            "topic": self.area_names[0],
            "stemRaw": "Which one?",
            "type": "multiple_choice",
            "choices": [{"label": "A", "text": "one"}, {"label": "B", "text": "two"}],
            "answers": ["B"],
            "answerText": "",
            "explanation": "Because.",
        }
        (candidate,) = self.translate([legacy])
        self.assertEqual(candidate.errors, {})
        self.assertEqual(candidate.cleaned["payload"]["answers"], ["B"])

    def test_a_document_that_cannot_be_read_is_rejected_whole(self):
        for document in ([], {"format": "other/v9", "questions": [{}]}, {"questions": []}, {"questions": "x"}):
            with self.assertRaises(ValidationError):
                json_format.read_document(document)
