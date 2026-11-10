from django.test import override_settings

from exams.imports.jobs import auto_approve, commit, processing
from exams.store import files, imports, questions
from exams.tests.imports.test_bulk_commit import AREAS, example_zip
from exams.tests.support import StorageTestCase


@override_settings(FOUNDRY_ENDPOINT="fake")
class BulkModeTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)
        for number in (1, 2, 3):
            self.add_question("dp-700", number)
        self.ann, self.boss = self.make_user("ann"), self.make_user("boss", "admin")
        self.upload("job1")

    def upload(self, job_id, **fields):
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

    def start(self, body, user=None):
        imports.create_job(
            imports.ImportJob(id="up1", user=(user or self.boss).username, kind="zip", status="uploaded")
        )
        files.put("imports", processing.source_name("up1"), example_zip(), "application/zip")
        self.login(user or self.boss)
        return self.client.post("/api/imports/up1/start/", {"exam": "dp-700", **body}, content_type="application/json")

    def test_replace_removes_every_old_question_and_numbers_the_new_ones_from_one(self):
        imports.update_job("job1", lambda job: setattr(job, "mode", "replace"))
        for row in imports.scan_items("job1"):
            imports.update_item("job1", row["index"], lambda item: setattr(item, "decision", "accepted"))
        numbers = commit.commit("job1", self.boss)
        self.assertEqual(numbers, list(range(1, 16)))
        self.assertEqual(len(questions.scan("dp-700", retired="show")), 15)
        self.assertNotIn("Stem of question 1", questions.get_question("dp-700", 1).stem)

    def test_add_mode_keeps_the_old_questions(self):
        for row in imports.scan_items("job1"):
            imports.update_item("job1", row["index"], lambda item: setattr(item, "decision", "accepted"))
        self.assertEqual(commit.commit("job1", self.boss), list(range(4, 19)))
        self.assertEqual(len(questions.scan("dp-700", retired="show")), 18)

    def test_auto_approve_accepts_valid_candidates_rejects_invalid_ones_and_queues_the_commit(self):
        imports.update_job("job1", lambda job: setattr(job, "auto_approve", True))
        imports.update_item(
            "job1", 0, lambda item: (item.errors.update({"stem": "Missing."}), setattr(item, "category", "attention"))
        )
        auto_approve.run("job1", "boss")
        job = imports.get_job("job1")
        self.assertEqual((job.status, job.stage, job.committer), ("committing", processing.WAITING, "boss"))
        decisions = [row["decision"] for row in sorted(imports.scan_items("job1"), key=lambda row: row["index"])]
        self.assertEqual((decisions[0], set(decisions[1:])), ("discarded", {"accepted"}))

    def test_auto_approved_questions_are_verified_by_the_admin(self):
        imports.update_job("job1", lambda job: setattr(job, "auto_approve", True))
        auto_approve.run("job1", "boss")
        commit.run_commit("job1")
        question = questions.get_question("dp-700", 4)
        self.assertEqual((question.status, question.verified_by, question.created_by), ("Verified", "boss", "boss"))
        self.assertEqual(imports.get_job("job1").status, "done")

    def test_only_admins_can_start_with_auto_approve_or_replace(self):
        for body in ({"auto_approve": True}, {"mode": "replace"}):
            self.assertEqual(self.start(body, self.ann).status_code, 403)
            imports.delete_job("up1")
        response = self.start({"auto_approve": True, "mode": "replace"})
        self.assertEqual(response.status_code, 202)
        job = imports.get_job("up1")
        self.assertEqual((job.auto_approve, job.mode), (True, "replace"))

    def test_an_unknown_mode_is_refused(self):
        self.assertEqual(self.start({"mode": "wipe"}).status_code, 400)
