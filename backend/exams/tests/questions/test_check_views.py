import json

from exams.questions import verification
from exams.store.clients import queue
from exams.tests.support import StorageTestCase


class CheckViewTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Ingest"])
        self.add_exam("ac-1", provider="acme")
        for number in range(1, 4):
            self.add_question("dp-700", number)
        self.add_question("ac-1", 1)
        self.keeper = self.make_user("keeper", "maintainer", maintained=["dp-700"])
        self.reader = self.make_user("reader")
        self.boss = self.make_user("boss", "admin")

    def as_user(self, user):
        self.client.cookies.clear()
        self.login(user)

    def messages(self):
        return [json.loads(m.content) for m in queue("verify-requests").receive_messages(max_messages=10)]

    def store_check(self, number, verdict="ok"):
        from exams.store import questions

        verification.save_result(
            questions.get_question("dp-700", number),
            {"verdict": verdict, "sources": [{"url": "https://learn.microsoft.com/x", "title": "t", "quote": "q"}]},
            run_id="r",
            model="m",
            seconds=1,
        )

    def test_an_admin_queues_the_check_of_one_question(self):
        self.as_user(self.boss)
        response = self.client.post("/api/questions/dp-700.2/check/")
        self.assertEqual((response.status_code, response.json()["queued"]), (202, 1))
        self.assertEqual(self.messages(), [{"exam": "dp-700", "numbers": [2]}])

    def test_only_admins_can_queue_a_check_but_maintainers_can_read_one(self):
        for user in (self.reader, self.keeper):
            self.as_user(user)
            self.assertEqual(self.client.post("/api/questions/dp-700.2/check/").status_code, 403)
            self.assertEqual(
                self.client.post("/api/exams/dp-700/checks/", {}, content_type="application/json").status_code, 403
            )
        self.assertEqual(self.messages(), [])
        self.as_user(self.keeper)
        self.assertEqual(self.client.get("/api/exams/dp-700/checks/").status_code, 200)

    def test_an_exam_without_a_source_cannot_be_checked(self):
        self.as_user(self.boss)
        self.assertEqual(self.client.post("/api/questions/ac-1.1/check/").status_code, 400)
        self.assertEqual(self.client.get("/api/questions/ac-1.1/check/").json()["checkable"], False)

    def test_the_question_check_is_read_back_with_its_sources(self):
        self.store_check(2, "outdated")
        self.as_user(self.keeper)
        data = self.client.get("/api/questions/dp-700.2/check/").json()
        self.assertEqual((data["checkable"], data["check"]["verdict"]), (True, "outdated"))
        self.assertEqual(data["check"]["sources"][0]["url"], "https://learn.microsoft.com/x")
        self.assertFalse(data["check"]["stale"])

    def test_a_question_without_a_check_answers_null(self):
        self.as_user(self.keeper)
        self.assertIsNone(self.client.get("/api/questions/dp-700.1/check/").json()["check"])

    def test_a_changed_question_marks_its_check_stale(self):
        self.store_check(1)
        self.change_question("dp-700", 1, stem="Something else entirely")
        self.as_user(self.keeper)
        self.assertTrue(self.client.get("/api/questions/dp-700.1/check/").json()["check"]["stale"])

    def test_the_exam_scan_queues_the_pending_questions_up_to_the_limit(self):
        self.store_check(1)
        self.as_user(self.boss)
        response = self.client.post("/api/exams/dp-700/checks/", {"limit": 1}, content_type="application/json")
        self.assertEqual((response.status_code, response.json()["queued"]), (202, 1))
        self.assertEqual(self.messages(), [{"exam": "dp-700", "numbers": [2]}])

    def test_the_exam_summary_counts_the_verdicts_and_lists_the_findings(self):
        self.store_check(1, "ok")
        self.store_check(2, "outdated")
        self.as_user(self.keeper)
        data = self.client.get("/api/exams/dp-700/checks/").json()
        self.assertEqual((data["checked"], data["summary"], data["pending"]), (2, {"ok": 1, "outdated": 1}, 1))
        self.assertEqual([item["number"] for item in data["findings"]], [2])

    def test_a_limit_that_is_not_a_whole_number_is_refused(self):
        self.as_user(self.boss)
        response = self.client.post("/api/exams/dp-700/checks/", {"limit": "many"}, content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_the_exam_scan_with_nothing_pending_queues_nothing(self):
        for number in range(1, 4):
            self.store_check(number)
        self.as_user(self.boss)
        response = self.client.post("/api/exams/dp-700/checks/", {}, content_type="application/json")
        self.assertEqual((response.status_code, response.json()["queued"]), (200, 0))

    def test_the_question_list_shows_unchecked_questions_with_a_preview_and_all_their_numbers(self):
        self.store_check(1)
        self.as_user(self.keeper)
        body = self.client.get("/api/exams/dp-700/checks/questions/").json()
        self.assertEqual([row["number"] for row in body["results"]], [2, 3])
        self.assertEqual(body["all_numbers"], [2, 3])
        self.assertIn("stem", body["results"][0]["question"])
        self.assertIsNone(body["results"][0]["check"])

    def test_the_question_list_can_show_findings_and_everything(self):
        self.store_check(1, "ok")
        self.store_check(2, "outdated")
        self.as_user(self.keeper)
        findings = self.client.get("/api/exams/dp-700/checks/questions/?show=findings").json()
        self.assertEqual([row["number"] for row in findings["results"]], [2])
        self.assertEqual(findings["results"][0]["check"]["verdict"], "outdated")
        everything = self.client.get("/api/exams/dp-700/checks/questions/?show=all").json()
        self.assertEqual(everything["all_numbers"], [1, 2, 3])
        self.assertEqual(self.client.get("/api/exams/dp-700/checks/questions/?show=nope").status_code, 400)

    def test_readers_cannot_list_the_questions_of_the_checks(self):
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/exams/dp-700/checks/questions/").status_code, 403)

    def test_an_admin_checks_the_selected_questions_even_when_they_were_checked_before(self):
        self.store_check(2)
        self.as_user(self.boss)
        response = self.client.post(
            "/api/exams/dp-700/checks/", {"numbers": [2, 3, 99, 3]}, content_type="application/json"
        )
        self.assertEqual((response.status_code, response.json()["queued"]), (202, 2))
        self.assertTrue(response.json()["since"])
        self.assertEqual(self.messages(), [{"exam": "dp-700", "numbers": [2, 3]}])

    def test_the_selection_must_be_a_list_of_whole_numbers(self):
        self.as_user(self.boss)
        for bad in ("2", [1, "x"], [1.5]):
            response = self.client.post("/api/exams/dp-700/checks/", {"numbers": bad}, content_type="application/json")
            self.assertEqual(response.status_code, 400, bad)

    def test_the_summary_counts_the_checks_made_since_a_moment(self):
        self.store_check(1)
        self.as_user(self.keeper)
        self.assertEqual(self.client.get("/api/exams/dp-700/checks/?since=2000-01-01T00:00:00").json()["checked_since"], 1)
        self.assertEqual(self.client.get("/api/exams/dp-700/checks/?since=2999-01-01T00:00:00").json()["checked_since"], 0)
