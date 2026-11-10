import json

from django.test import override_settings

from exams.imports.jobs import commit, processing
from exams.store import files, imports, panels, questions
from exams.tests.imports.test_bulk_commit import AREAS
from exams.tests.support import StorageTestCase

HTML = "<p>Overview</p><table><tr><td>Server1</td></tr></table>"


def document(**study):
    return {
        "format": "certprepper-questions/v2",
        "provider": "Microsoft",
        "areas": AREAS,
        "case_studies": [{"id": "cs", "kind": "case_study", "title": "Contoso", **study}],
        "questions": [
            {
                "type": "choice",
                "area": AREAS[0],
                "text": "Which server?",
                "case_study": "cs",
                "choices": [{"text": "Server1", "correct": True}, {"text": "Server2"}],
                "explanation": "Because.",
            }
        ],
    }


@override_settings(FOUNDRY_ENDPOINT="fake")
class HtmlPanelTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)
        self.boss = self.make_user("boss", "admin")

    def process(self, doc):
        imports.create_job(
            imports.ImportJob(
                id="j1", user="boss", kind="json", exam="dp-700", status="processing", stage=processing.WAITING
            )
        )
        files.put("imports", processing.source_name("j1"), json.dumps(doc).encode(), "application/json")
        processing.process_document("j1")
        return imports.fetch_items("j1", [0])[0]

    def test_a_case_study_given_as_html_is_kept_as_html(self):
        item = self.process(document(html=HTML))
        self.assertEqual(item.errors, {})
        self.assertEqual(item.data["new_panel"]["html"], HTML)
        imports.update_item("j1", 0, lambda stored: setattr(stored, "decision", "accepted"))
        commit.commit("j1", self.boss)
        question = questions.scan("dp-700")[0]
        panel = panels.get_panel("dp-700", question["panel_id"])
        self.assertEqual((panel.html, panel.markdown, panel.kind), (HTML, "", "case_study"))

    def test_markdown_case_studies_still_work(self):
        item = self.process(document(text="Overview **text**"))
        self.assertEqual((item.errors, item.data["new_panel"]["markdown"]), ({}, "Overview **text**"))

    def test_a_case_study_with_neither_text_nor_html_is_an_error(self):
        item = self.process(document())
        self.assertIn("new_panel.markdown", item.errors)
