from django.test import SimpleTestCase

from exams.imports.jobs.candidate import find_area, read_areas, read_panels, validated

AREAS = [{"id": 1, "name": "Storage"}]


class CandidateHelperTests(SimpleTestCase):
    def test_areas_are_found_ignoring_case(self):
        self.assertEqual(find_area(AREAS, "STORAGE")["id"], 1)
        self.assertIsNone(find_area(AREAS, "Network"))

    def test_only_named_areas_are_read(self):
        self.assertEqual(read_areas({"areas": ["A", " ", 3, "B"]}), ["A", "B"])
        self.assertEqual(read_areas({}), [])

    def test_panels_are_keyed_by_id_with_the_mapped_fields(self):
        panels = read_panels([{"id": "p", "text": "t", "kind": "k"}, {"id": 3}, "x"], markdown="text", kind="kind")
        self.assertEqual(panels, {"p": {"markdown": "t", "kind": "k"}})

    def test_an_invalid_submission_returns_the_problems(self):
        cleaned, problems = validated({"type": "nope", "stem": "", "area_id": 1, "payload": {}}, AREAS)
        self.assertIsNone(cleaned)
        self.assertTrue(problems)
