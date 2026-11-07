import re
from unittest import mock

from django.test import SimpleTestCase, override_settings

from exams.ai import llm
from exams.imports.pdf import areas as pdf_areas
from exams.imports.pdf import job as pdf_job
from exams.store import imports
from exams.tests.support import StorageTestCase

NAMES = ["Cloud concepts", "Security"]


def by_keyword(system, parts, schema):
    assert schema["properties"]["areas"]["items"]["properties"]["area"]["enum"] == NAMES
    found = re.findall(r"^\[(\d+)\] (.*)$", parts[0]["text"], re.M)
    return {
        "areas": [{"index": int(index), "area": NAMES[1] if "firewall" in line else NAMES[0]} for index, line in found]
    }


@override_settings(FOUNDRY_ENDPOINT="fake")
class ClassifyTests(SimpleTestCase):
    def test_every_question_gets_one_of_the_listed_areas(self):
        with mock.patch.object(llm, "FAKE_HANDLER", by_keyword):
            chosen, usage = pdf_areas.classify(NAMES, ["What is IaaS?", "Which firewall rule blocks traffic?"])
        self.assertEqual(chosen, ["Cloud concepts", "Security"])
        self.assertGreater(usage.prompt, 0)

    def test_a_question_the_model_skipped_or_misnamed_is_none(self):
        handler = lambda system, parts, schema: {"areas": [{"index": 0, "area": "Elsewhere"}]}
        with mock.patch.object(llm, "FAKE_HANDLER", handler):
            self.assertEqual(pdf_areas.classify(NAMES, ["a", "b"])[0], [None, None])

    def test_questions_go_through_in_batches(self):
        calls = []

        def handler(system, parts, schema):
            calls.append(parts[0]["text"].count("\n["))
            return {"areas": []}

        with mock.patch.object(llm, "FAKE_HANDLER", handler), mock.patch.object(pdf_areas, "BATCH", 2):
            pdf_areas.classify(NAMES, ["a", "b", "c"])
        self.assertEqual(len(calls), 2)


@override_settings(FOUNDRY_ENDPOINT="fake")
class SortIntoGivenTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.job = imports.create_job(
            imports.ImportJob(
                id="j1",
                user="ann",
                kind="pdf",
                status="processing",
                new_exam={"code": "X-1", "title": "T", "provider": "p", "areas_given": NAMES},
            )
        )

    def raws(self):
        return [{"text": "What is IaaS?", "area": ""}, {"text": "Which firewall rule blocks traffic?", "area": ""}]

    def test_the_model_sorts_the_questions_and_the_tokens_are_counted(self):
        raws = self.raws()
        with mock.patch.object(llm, "FAKE_HANDLER", by_keyword):
            names = pdf_job.assign_areas(self.job, raws)
        self.assertEqual((names, [raw["area"] for raw in raws]), (NAMES, ["Cloud concepts", "Security"]))
        self.assertGreater(imports.get_job("j1").tokens_in, 0)

    def test_a_failing_model_still_leaves_every_question_in_a_listed_area(self):
        def down(system, parts, schema):
            raise llm.LlmError("the model is down")

        raws = self.raws()
        with mock.patch.object(llm, "FAKE_HANDLER", down):
            pdf_job.assign_areas(self.job, raws)
        self.assertTrue(all(raw["area"] in NAMES for raw in raws))
