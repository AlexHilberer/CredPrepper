from unittest import mock

from django.test import override_settings

from exams.ai import embeddings
from exams.imports.jobs import auto_approve, commit, processing
from exams.store import files, imports, questions
from exams.tests.imports.test_bulk_commit import AREAS, example_zip
from exams.tests.support import StorageTestCase


@override_settings(FOUNDRY_ENDPOINT="fake")
class OnlyNewTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)
        self.boss = self.make_user("boss", "admin")
        self.run_job("probe")
        data = imports.get_item("probe", 0).data
        for number in (1, 2):  # the exam already has the file's first question, stored as it would be
            question = self.add_question(
                "dp-700", number, type=data["type"], stem=data["stem"], payload=data["payload"], answer_text=""
            )
            embeddings.refresh_question(question)
        imports.delete_job("probe")

    def run_job(self, job_id, **fields):
        imports.create_job(
            imports.ImportJob(
                id=job_id,
                user="boss",
                kind="zip",
                exam="dp-700",
                status="processing",
                stage=processing.WAITING,
                **fields,
            )
        )
        files.put("imports", processing.source_name(job_id), example_zip(), "application/zip")
        processing.process_document(job_id)

    def decisions(self, job_id):
        return {row["index"]: row["decision"] for row in imports.scan_items(job_id)}

    def test_without_the_option_a_duplicate_waits_for_the_reviewer(self):
        self.run_job("plain")
        self.assertEqual(self.decisions("plain")[0], "pending")

    def test_with_the_option_the_questions_the_exam_has_are_skipped_and_the_rest_wait(self):
        self.run_job("new", only_new=True)
        decisions = self.decisions("new")
        self.assertEqual(decisions[0], "discarded")
        self.assertEqual({decision for index, decision in decisions.items() if index != 0}, {"pending"})
        self.assertTrue(any("Already in the exam" in note for note in imports.get_item("new", 0).issues))

    def test_an_auto_approved_load_adds_only_the_new_questions(self):
        self.run_job("auto", only_new=True, auto_approve=True)
        auto_approve.run("auto", "boss")
        commit.run_commit("auto")
        self.assertEqual(len(questions.scan("dp-700", retired="show")), 2 + 14)

    def test_when_the_duplicate_check_cannot_run_nothing_is_added(self):
        with mock.patch("exams.imports.jobs.processing.find_matches", return_value=None):
            self.run_job("blind", only_new=True)
        job = imports.get_job("blind")
        self.assertEqual(job.status, "failed")
        self.assertIn("duplicate check", job.error)
        self.assertEqual(imports.scan_items("blind"), [])

    def test_without_the_option_a_failed_duplicate_check_still_lets_the_job_through(self):
        with mock.patch("exams.imports.jobs.processing.find_matches", return_value=None):
            self.run_job("plain-blind")
        self.assertEqual(imports.get_job("plain-blind").status, "review")

    def start(self, body, user="boss"):
        imports.create_job(imports.ImportJob(id="up1", user=user, kind="zip", status="uploaded"))
        files.put("imports", processing.source_name("up1"), example_zip(), "application/zip")
        self.login(self.boss if user == "boss" else self.make_user(user))
        return self.client.post("/api/imports/up1/start/", {"exam": "dp-700", **body}, content_type="application/json")

    def test_anyone_can_ask_for_only_new_questions_on_the_start_call(self):
        response = self.start({"only_new": True}, user="ann")
        self.assertEqual(response.status_code, 202)
        self.assertTrue(imports.get_job("up1").only_new)
        self.assertTrue(response.json()["only_new"])

    def test_only_new_cannot_be_combined_with_replace(self):
        self.assertEqual(self.start({"only_new": True, "mode": "replace"}).status_code, 400)
