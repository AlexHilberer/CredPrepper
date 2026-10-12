from exams.problems import problems_of
from exams.store import catalog, questions

from .support import StorageTestCase


class ProblemKindTests(StorageTestCase):
    def test_a_question_can_have_both_problems_and_each_can_be_accepted(self):
        row = {"area_id": 0, "type": "answer_reveal", "accepted": "reveal_only"}
        self.assertEqual(problems_of(row), [{"id": "no_area", "label": "No area", "accepted": False}, {"id": "reveal_only", "label": "Reveal only", "accepted": True}])
        self.assertEqual(problems_of({"area_id": 3, "type": "multiple_choice", "accepted": None}), [])
        self.assertEqual([problem["id"] for problem in problems_of({"area_id": 3, "type": "answer_reveal"})], ["reveal_only"])


class AcceptProblemTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()  # demo-100: question 2 has no area, question 3 is a reveal question
        self.admin = self.make_user("boss", "admin")
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])
        self.login(self.keeper)

    def accept(self, number, problem="reveal_only", accepted=True):
        return self.client.post(f"/api/questions/demo-100.{number}/accept/", {"problem": problem, "accepted": accepted}, content_type="application/json")

    def review(self, query="?kind=problems"):
        return self.client.get(f"/api/review/{query}").json()

    def test_reveal_questions_are_a_problem_until_a_reviewer_accepts_them(self):
        before = self.review()
        self.assertEqual([(q["number"], [p["id"] for p in q["problems"]]) for q in before["results"]], [(2, ["no_area"]), (3, ["reveal_only"])])
        version, status = catalog.get_exam("demo-100").version, questions.get_question("demo-100", 3).status
        response = self.accept(3)
        self.assertEqual((response.status_code, response.json()["problems"]), (200, [{"id": "reveal_only", "label": "Reveal only", "accepted": True}]))
        after = self.review()
        self.assertEqual(([q["number"] for q in after["results"]], after["kinds"]["problems"]), ([2], 1))
        self.assertEqual((catalog.get_exam("demo-100").version, questions.get_question("demo-100", 3).status), (version, status))

    def test_an_accepted_problem_can_be_reopened(self):
        self.accept(3)
        self.assertEqual(self.accept(3, accepted=False).json()["problems"][0]["accepted"], False)
        self.assertEqual([q["number"] for q in self.review()["results"]], [2, 3])

    def test_accepting_one_problem_leaves_the_other_open(self):
        self.add_question("demo-100", 9, type="answer_reveal", area_id=0)
        self.accept(9)
        listed = {q["number"]: q["problems"] for q in self.review()["results"]}
        self.assertEqual([(p["id"], p["accepted"]) for p in listed[9]], [("no_area", False), ("reveal_only", True)])

    def test_only_problems_the_question_has_can_be_accepted(self):
        self.assertEqual(self.accept(1).status_code, 400)
        self.assertEqual(self.accept(3, problem="no_area").status_code, 400)
        self.assertEqual(self.accept(3, problem="nope").status_code, 400)
        self.assertEqual(self.accept(3, accepted="yes").status_code, 400)
        self.assertEqual(self.client.post("/api/questions/demo-100.99/accept/", {"problem": "x", "accepted": True}, content_type="application/json").status_code, 404)

    def test_only_maintainers_of_the_exam_and_admins_may_accept(self):
        for user, status in ((self.make_user("plain"), 403), (self.make_user("elsewhere", "maintainer", maintained=["other"]), 403), (self.keeper, 200), (self.admin, 200)):
            self.login(user)
            self.assertEqual(self.accept(3).status_code, status, user.username)

    def test_a_re_import_keeps_hand_set_areas_and_accepted_problems(self):
        self.accept(3)
        self.login(self.admin)
        self.client.post("/api/exams/demo-100/questions/area/", {"number": 2, "area_id": self.area_id("Compute")}, content_type="application/json")
        self.import_fixtures()
        self.assertEqual((questions.get_question("demo-100", 2).area_id, questions.get_question("demo-100", 3).accepted), (self.area_id("Compute"), "reveal_only"))
        self.assertEqual(self.review()["kinds"]["problems"], 0)
