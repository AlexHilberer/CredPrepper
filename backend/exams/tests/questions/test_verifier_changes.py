from exams.questions import verification
from exams.store import questions
from exams.tests.support import StorageTestCase

CHOICES = {
    "choices": [{"label": "A", "text": "Blob"}, {"label": "B", "text": "Queue"}, {"label": "C", "text": "Table"}],
    "answers": ["A"],
}
SOURCE = [{"url": "https://learn.microsoft.com/x", "title": "t", "quote": "q"}]


class VerifierChangeTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Ingest"])
        self.add_question(
            "dp-700",
            1,
            type="multiple_choice",
            stem="Which service?",
            explanation="Old.",
            payload=CHOICES,
            status="Verified",
            verified_by="keeper",
            verified_at="2026-01-01T00:00:00Z",
        )
        self.keeper = self.make_user("keeper", "maintainer", maintained=["dp-700"])
        self.reader = self.make_user("reader")

    def verdict(self, **extra):
        return {"verdict": "answer_differs", "sources": SOURCE, "explanation": "Docs say Queue.", **extra}

    def run_check(self, **extra):
        question = questions.get_question("dp-700", 1)
        return verification.save_result(question, self.verdict(**extra), run_id="r1", model="m", seconds=1)

    def test_a_proposed_answer_changes_the_question_and_sends_it_back_to_review(self):
        record = self.run_check(corrected_answers=["Queue"], corrected_explanation="Queues carry messages.")
        question = questions.get_question("dp-700", 1)
        self.assertEqual(question.payload["answers"], ["B"])
        self.assertEqual((question.status, question.verified_by, question.explanation), ("Unverified", "", "Queues carry messages."))
        self.assertEqual(question.previous["payload"]["answers"], ["A"])
        self.assertEqual((question.previous["status"], question.previous["verified_by"]), ("Verified", "keeper"))
        self.assertTrue(record.applied)
        self.assertFalse(verification.check_data(record, question)["stale"])

    def test_a_second_change_keeps_the_version_nobody_has_reviewed_yet(self):
        self.run_check(corrected_stem="Which storage service holds messages?")
        self.run_check(corrected_stem="Which service queues messages?")
        question = questions.get_question("dp-700", 1)
        self.assertEqual(question.stem, "Which service queues messages?")
        self.assertEqual(question.previous["stem"], "Which service?")

    def test_a_verdict_that_is_fine_or_a_proposal_that_does_not_fit_changes_nothing(self):
        self.assertFalse(self.run_check(verdict="ok", corrected_stem="Changed?").applied)
        self.assertFalse(self.run_check(corrected_answers=["Not a choice"]).applied)
        self.assertFalse(self.run_check(corrected_answers=["Blob"]).applied)
        question = questions.get_question("dp-700", 1)
        self.assertEqual((question.stem, question.status, question.previous), ("Which service?", "Verified", {}))

    def test_answers_are_only_changed_in_multiple_choice_questions(self):
        self.add_question("dp-700", 2, stem="Name it.", answer_text="a")
        question = questions.get_question("dp-700", 2)
        self.assertEqual(verification.proposal_of(question, {"corrected_answers": ["x"]}), {})

    def test_verifying_accepts_the_change_and_forgets_the_old_version(self):
        self.run_check(corrected_stem="New?")
        self.login(self.keeper)
        self.assertEqual(self.client.post("/api/questions/dp-700.1/verify/").status_code, 200)
        question = questions.get_question("dp-700", 1)
        self.assertEqual((question.status, question.previous), ("Verified", {}))

    def test_a_maintainer_can_restore_the_old_version_and_a_reader_cannot_see_or_do_it(self):
        self.run_check(corrected_stem="New?", corrected_answers=["Table"])
        self.login(self.reader)
        self.assertNotIn("previous", self.client.get("/api/questions/dp-700.1/").json())
        self.assertEqual(self.client.post("/api/questions/dp-700.1/restore/").status_code, 403)
        self.client.cookies.clear()
        self.login(self.keeper)
        self.assertEqual(self.client.get("/api/questions/dp-700.1/").json()["previous"]["stem"], "Which service?")
        body = self.client.post("/api/questions/dp-700.1/restore/").json()
        self.assertEqual((body["stem"], body["payload"]["answers"], body["status"]), ("Which service?", ["A"], "Verified"))
        self.assertNotIn("previous", body)
        self.assertEqual(self.client.post("/api/questions/dp-700.1/restore/").status_code, 400)

    def test_a_question_edited_by_a_person_after_the_verifier_cannot_be_restored(self):
        self.run_check(corrected_stem="New?")
        self.change_question("dp-700", 1, stem="Fixed by hand?", updated_by="keeper")
        self.login(self.keeper)
        response = self.client.post("/api/questions/dp-700.1/restore/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(questions.get_question("dp-700", 1).stem, "Fixed by hand?")

    def test_a_check_saved_after_the_question_changed_underneath_it_does_not_apply_its_proposal(self):
        question = questions.get_question("dp-700", 1)
        record = verification.save_result(
            question, self.verdict(corrected_stem="New?"), run_id="r1", model="m", seconds=1, may_apply=False
        )
        self.assertFalse(record.applied)
        self.assertEqual(questions.get_question("dp-700", 1).stem, "Which service?")
