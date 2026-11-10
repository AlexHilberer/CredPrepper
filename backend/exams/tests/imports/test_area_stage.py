import json
from unittest.mock import patch

from django.test import override_settings

from exams.ai import llm
from exams.imports.jobs import area_stage, processing
from exams.store import files, imports
from exams.tests.imports.test_bulk_commit import AREAS
from exams.tests.imports.test_bulk_v2 import V2
from exams.tests.support import StorageTestCase


def document(*areas):
    questions = [
        {
            "type": "choice",
            "text": f"Which service number {number}?",
            "choices": [{"text": "one", "correct": True}, {"text": "two"}],
            "explanation": "Because.",
            **({"area": area} if area else {}),
        }
        for number, area in enumerate(areas, 1)
    ]
    return {"format": V2["format"], "provider": "Microsoft", "areas": AREAS, "questions": questions}


@override_settings(FOUNDRY_ENDPOINT="fake")
class AreaStageTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)

    def process(self, areas):
        imports.create_job(
            imports.ImportJob(
                id="j1", user="u", kind="json", exam="dp-700", status="processing", stage=processing.WAITING
            )
        )
        files.put("imports", processing.source_name("j1"), json.dumps(document(*areas)).encode(), "application/json")
        processing.process_document("j1")
        return [imports.fetch_items("j1", [i])[i] for i in range(len(areas))]

    def test_a_question_without_an_area_gets_the_one_the_model_picks_and_a_note(self):
        with patch.object(area_stage.pdf_areas, "classify", return_value=([AREAS[1]], llm.Usage())) as classify:
            items = self.process([AREAS[0], None, AREAS[2]])
        self.assertEqual(classify.call_args.args[0], AREAS)
        self.assertEqual(len(classify.call_args.args[1]), 1)
        self.assertEqual([item.errors.get("area") for item in items], [None, None, None])
        self.assertEqual([item.area_name for item in items], [AREAS[0], AREAS[1], AREAS[2]])
        self.assertTrue(any("Area suggested" in note for note in items[1].issues))
        self.assertFalse(any("Area suggested" in note for note in items[0].issues))

    def test_given_areas_are_never_overridden_and_no_model_call_is_made(self):
        with patch.object(area_stage.pdf_areas, "classify") as classify:
            self.process([AREAS[0], AREAS[1], AREAS[2]])
        classify.assert_not_called()

    def test_when_the_model_fails_the_question_stays_without_area_and_asks_for_one(self):
        with patch.object(area_stage.pdf_areas, "classify", side_effect=llm.LlmError("down")):
            items = self.process([None, AREAS[1], AREAS[2]])
        self.assertEqual(items[0].errors.get("area"), "Set the area.")
        self.assertEqual(items[0].category, "attention")
