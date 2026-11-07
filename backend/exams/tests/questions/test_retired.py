from exams.store import catalog, questions
from exams.tests.support import StorageTestCase


class RetiredQuestionTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])
        self.other = self.make_user("other", "maintainer", maintained=["other-200"])
        self.reader = self.make_user("reader")

    def retire(self, user, number=2, **body):
        self.client.cookies.clear()
        self.login(user)
        return self.client.post(
            f"/api/questions/demo-100.{number}/retire/",
            {"retired": True, "reason": "Service retired", **body},
            content_type="application/json",
        )

    def as_user(self, user):
        self.client.cookies.clear()
        self.login(user)

    def numbers(self, query=""):
        return [
            q["number"]
            for q in self.client.get(f"/api/exams/demo-100/questions/?page_size=50{query}").json()["results"]
        ]

    def test_a_maintainer_retires_a_question_and_it_leaves_every_practice_view(self):
        before = catalog.get_exam("demo-100")
        body = self.retire(self.keeper).json()
        self.assertEqual((body["retired"], body["retired_reason"]), (True, "Service retired"))
        question = questions.get_question("demo-100", 2)
        self.assertEqual((question.retired_by, bool(question.retired_at), question.deleted_at), ("keeper", True, ""))
        exam = catalog.get_exam("demo-100")
        self.assertEqual((exam.counts["questions"], exam.counts["retired"]), (before.counts["questions"] - 1, 1))
        self.assertNotEqual(exam.version, before.version)
        self.assertNotIn(2, self.numbers())
        detail = self.client.get("/api/exams/demo-100/").json()
        self.assertEqual((detail["question_count"], detail["retired_count"]), (before.counts["questions"] - 1, 1))
        self.assertEqual(
            self.client.post("/api/exams/demo-100/exam/", {"count": 1}, content_type="application/json").status_code,
            200,
        )

    def test_the_filter_shows_retired_questions_or_only_them(self):
        self.retire(self.keeper)
        self.assertIn(2, self.numbers("&retired=show"))
        self.assertEqual(self.numbers("&retired=only"), [2])
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?retired=maybe").status_code, 400)
        self.assertEqual(self.client.get("/api/questions/demo-100.2/").json()["retired"], True)

    def test_the_review_menu_lists_retired_questions_for_their_maintainers(self):
        self.retire(self.keeper)
        self.as_user(self.keeper)
        review = self.client.get("/api/review/?kind=retired").json()
        self.assertEqual(([q["number"] for q in review["results"]], review["kinds"]["retired"]), ([2], 1))
        self.as_user(self.other)
        self.assertEqual(self.client.get("/api/review/?kind=retired").json()["results"], [])

    def test_a_retired_question_is_reactivated_and_the_reason_cleared(self):
        self.retire(self.keeper)
        self.client.post("/api/questions/demo-100.2/retire/", {"retired": False}, content_type="application/json")
        question = questions.get_question("demo-100", 2)
        self.assertEqual((question.retired, question.retired_reason, question.retired_by), (False, "", ""))
        self.assertIn(2, self.numbers())
        self.assertEqual(catalog.get_exam("demo-100").counts["retired"], 0)

    def test_only_maintainers_of_the_exam_may_retire(self):
        self.assertEqual(self.retire(self.reader).status_code, 403)
        self.assertEqual(self.retire(self.other).status_code, 403)
        self.assertEqual(self.retire(self.keeper, reason="x" * 2001).status_code, 400)
        self.assertFalse(questions.get_question("demo-100", 2).retired)

    def test_import_and_edits_leave_a_retired_question_alone(self):
        from exams.questions.question_edits import apply_edits

        self.retire(self.keeper, 3)
        stem = questions.get_question("demo-100", 3).stem
        self.import_fixtures()
        self.assertEqual(
            (questions.get_question("demo-100", 3).retired, questions.get_question("demo-100", 3).stem), (True, stem)
        )
        lines = []
        apply_edits([{"exam": "demo-100", "number": 3, "set": {"stem": "Changed"}}], lines.append)
        self.assertEqual((questions.get_question("demo-100", 3).stem, lines), (stem, ["skipped demo-100.3: retired"]))
