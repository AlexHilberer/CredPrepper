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

    def test_the_question_list_shows_unchecked_questions_with_a_preview_and_all_their_ids(self):
        self.store_check(1)
        self.as_user(self.keeper)
        body = self.client.get("/api/checks/questions/?exam=dp-700").json()
        self.assertEqual([row["id"] for row in body["results"]], ["dp-700.2", "dp-700.3"])
        self.assertEqual(body["all_ids"], ["dp-700.2", "dp-700.3"])
        self.assertIn("stem", body["results"][0]["question"])
        self.assertEqual(body["results"][0]["exam_code"], "DP-700")
        self.assertIsNone(body["results"][0]["check"])

    def test_the_question_list_can_show_findings_and_everything(self):
        self.store_check(1, "ok")
        self.store_check(2, "outdated")
        self.as_user(self.keeper)
        findings = self.client.get("/api/checks/questions/?exam=dp-700&show=findings").json()
        self.assertEqual([row["id"] for row in findings["results"]], ["dp-700.2"])
        self.assertEqual(findings["results"][0]["check"]["verdict"], "outdated")
        everything = self.client.get("/api/checks/questions/?exam=dp-700&show=all").json()
        self.assertEqual(everything["all_ids"], ["dp-700.1", "dp-700.2", "dp-700.3"])
        self.assertEqual(self.client.get("/api/checks/questions/?show=nope").status_code, 400)

    def test_without_an_exam_the_list_covers_every_checkable_exam_the_user_maintains(self):
        self.add_exam("dp-800", areas=["Ingest"])
        self.add_question("dp-800", 1)
        self.as_user(self.boss)
        body = self.client.get("/api/checks/questions/?show=all").json()
        self.assertEqual(sorted(body["all_ids"]), ["dp-700.1", "dp-700.2", "dp-700.3", "dp-800.1"])
        self.assertNotIn("ac-1.1", body["all_ids"])
        self.as_user(self.keeper)
        self.assertEqual(len(self.client.get("/api/checks/questions/?show=all").json()["all_ids"]), 3)

    def test_the_list_is_searched_by_the_words_of_the_question(self):
        self.add_question("dp-700", 4, stem="Which storage tier is cheapest for archives?")
        self.as_user(self.boss)
        body = self.client.get("/api/checks/questions/?show=all&q=cheapest archives").json()
        self.assertEqual(body["all_ids"], ["dp-700.4"])
        self.assertEqual(self.client.get("/api/checks/questions/?show=all&q=nothing like this").json()["all_ids"], [])

    def test_readers_and_other_exams_are_refused(self):
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/checks/questions/").status_code, 403)
        self.as_user(self.keeper)
        self.assertEqual(self.client.get("/api/checks/questions/?exam=ac-1").status_code, 403)

    def test_an_admin_checks_the_selected_questions_even_when_they_were_checked_before(self):
        self.store_check(2)
        self.as_user(self.boss)
        response = self.client.post(
            "/api/checks/selected/",
            {"questions": ["dp-700.2", "dp-700.3", "dp-700.99", "ac-1.1", "dp-700.3"]},
            content_type="application/json",
        )
        self.assertEqual((response.status_code, response.json()["queued"]), (202, 2))
        self.assertTrue(response.json()["since"])
        self.assertEqual(self.messages(), [{"exam": "dp-700", "numbers": [2, 3]}])

    def test_only_admins_select_questions_and_the_selection_must_be_a_list_of_ids(self):
        self.as_user(self.keeper)
        body = {"questions": ["dp-700.1"]}
        self.assertEqual(self.client.post("/api/checks/selected/", body, content_type="application/json").status_code, 403)
        self.as_user(self.boss)
        for bad in ("dp-700.1", [1, 2]):
            response = self.client.post("/api/checks/selected/", {"questions": bad}, content_type="application/json")
            self.assertEqual(response.status_code, 400, bad)

    def test_the_progress_counts_the_selected_checks_made_since_a_moment(self):
        self.store_check(1)
        self.as_user(self.keeper)
        url = "/api/checks/selected/?questions=dp-700.1,dp-700.2&since="
        self.assertEqual(self.client.get(url + "2000-01-01T00:00:00").json()["checked_since"], 1)
        self.assertEqual(self.client.get(url + "2999-01-01T00:00:00").json()["checked_since"], 0)

    def test_odd_digits_in_ids_and_numbers_do_not_break_the_requests(self):
        self.as_user(self.boss)
        self.assertEqual(self.client.get("/api/checks/selected/?questions=dp-700.²&since=x").status_code, 200)
        response = self.client.post("/api/checks/selected/", {"questions": ["dp-700.②"]}, content_type="application/json")
        self.assertEqual((response.status_code, response.json()["queued"]), (200, 0))
        self.assertEqual(self.client.get("/api/checks/questions/?exam=dp-700&show=all&q=%C2%B2").status_code, 200)

    def test_searching_all_exams_needs_a_few_characters(self):
        self.as_user(self.boss)
        self.assertEqual(self.client.get("/api/checks/questions/?show=all&q=ab").status_code, 400)
        self.assertEqual(self.client.get("/api/checks/questions/?exam=dp-700&show=all&q=ab").status_code, 200)

    def test_a_question_whose_check_failed_is_listed_as_not_checked(self):
        self.store_check(1, "failed")
        self.store_check(2, "ok")
        self.as_user(self.keeper)
        body = self.client.get("/api/checks/questions/?exam=dp-700").json()
        self.assertEqual(body["all_ids"], ["dp-700.1", "dp-700.3"])
