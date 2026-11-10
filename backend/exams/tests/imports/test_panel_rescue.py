import json
import re
from unittest import mock

from django.test import override_settings

from exams.ai import llm
from exams.imports.jobs import processing
from exams.store import files, imports
from exams.store import panels as panel_store
from exams.store.records import Panel
from exams.tests.imports.test_bulk_commit import AREAS
from exams.tests.support import StorageTestCase

PANELS = [
    {"id": "network", "kind": "case_study", "title": "Contoso network", "text": "Server1 has the address 10.0.0.4."},
    {"id": "storage", "kind": "scenario", "title": "Fabrikam storage", "text": "Account1 is a premium account."},
]


def question(text, **fields):
    return {
        "type": "choice",
        "area": AREAS[0],
        "text": text,
        "choices": [{"text": "10.0.0.4", "correct": True}, {"text": "10.0.0.5"}],
        "explanation": "Because.",
        **fields,
    }


class Model:
    """A completeness check that wants the address of Server1 in a shown case study, and a rescue that picks by name."""

    def __init__(self, pick):
        self.pick, self.rescue_calls = pick, 0

    def __call__(self, system, parts, schema):
        listing = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
        if "checks" in schema["properties"]:
            pieces = re.split(r"(?:^|\n\n)\[(\d+)\] ", listing)[1:]
            items = list(zip(pieces[0::2], pieces[1::2]))
            return {
                "checks": [
                    {
                        "index": int(index),
                        "complete": "Server1" not in body or "10.0.0.4." in body,
                        "reason": "The case study is missing.",
                    }
                    for index, body in items
                ]
            }
        self.rescue_calls += 1
        titles = re.findall(r"\[(\d+)\] ([^:]+):", listing)
        chosen = next((int(index) for index, title in titles if title == self.pick), -1)
        return {"choice": chosen, "reason": "It names the server."}


@override_settings(FOUNDRY_ENDPOINT="fake")
class PanelRescueTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)

    def process(self, model, questions):
        doc = {"format": "certprepper-questions/v2", "areas": AREAS, "case_studies": PANELS, "questions": questions}
        imports.create_job(
            imports.ImportJob(
                id="j1", user="u", kind="json", exam="dp-700", status="processing", stage=processing.WAITING
            )
        )
        files.put("imports", processing.source_name("j1"), json.dumps(doc).encode(), "application/json")
        with mock.patch.object(llm, "FAKE_HANDLER", model):
            processing.process_document("j1")
        return [imports.fetch_items("j1", [i])[i] for i in range(len(questions))]

    def test_a_discarded_question_gets_the_case_study_that_makes_it_work(self):
        model = Model("Contoso network")
        items = self.process(model, [question("What is the address of Server1?"), question("Fine question")])
        self.assertEqual((items[0].check, items[0].decision), ("", "pending"))
        self.assertEqual(items[0].data["new_panel"]["title"], "Contoso network")
        self.assertTrue(any("Contoso network" in note for note in items[0].issues))
        self.assertEqual(model.rescue_calls, 1)

    def test_when_no_case_study_helps_the_question_stays_discarded(self):
        items = self.process(Model("none"), [question("What is the address of Server1?")])
        self.assertEqual((items[0].decision, bool(items[0].check)), ("discarded", True))

    def test_a_case_study_that_does_not_fix_it_is_not_attached(self):
        items = self.process(Model("Fabrikam storage"), [question("What is the address of Server1?")])
        self.assertEqual((items[0].decision, items[0].data.get("new_panel")), ("discarded", None))

    def test_a_question_that_already_has_a_case_study_is_not_rescued(self):
        model = Model("Fabrikam storage")
        self.process(model, [question("What is the address of Server1?", case_study="storage")])
        self.assertEqual(model.rescue_calls, 0)

    def test_a_case_study_already_in_the_exam_can_be_the_match(self):
        panel_store.save_panel(
            Panel(
                exam="dp-700",
                id="old1",
                kind="case_study",
                ref="r",
                title="Existing network",
                markdown=PANELS[0]["text"],
            )
        )
        doc = {
            "format": "certprepper-questions/v2",
            "areas": AREAS,
            "questions": [question("What is the address of Server1?")],
        }
        imports.create_job(
            imports.ImportJob(
                id="j1", user="u", kind="json", exam="dp-700", status="processing", stage=processing.WAITING
            )
        )
        files.put("imports", processing.source_name("j1"), json.dumps(doc).encode(), "application/json")
        with mock.patch.object(llm, "FAKE_HANDLER", Model("Existing network")):
            processing.process_document("j1")
        item = imports.fetch_items("j1", [0])[0]
        self.assertEqual(
            (item.decision, item.data.get("panel_id"), item.data.get("new_panel")), ("pending", "old1", None)
        )

    def test_questions_rescued_with_the_same_file_case_study_share_one_panel(self):
        from exams.imports.jobs import commit

        self.make_user("boss", "admin")
        items = self.process(
            Model("Contoso network"), [question("What is the address of Server1?"), question("Server1 address again?")]
        )
        self.assertEqual([item.panel_key for item in items], ["network", "network"])
        for item in items:
            imports.update_item("j1", item.index, lambda stored: setattr(stored, "decision", "accepted"))
        commit.commit("j1", self.make_user("ann"))
        self.assertEqual(len(panel_store.list_panels("dp-700")), 1)
