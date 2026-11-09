import json

from exams.store import lifecycle
from exams.tests.support import StorageTestCase


class ExamModeApiTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("quiz-1", areas=("Compute", "Network"))
        for number in range(1, 13):
            self.add_question("quiz-1", number, area_id=1 + number % 2)
        self.add_question("quiz-1", 13, status="Unverified")
        self.user = self.make_user("tester")
        self.login(self.user)

    def start(self, body):
        return self.client.post("/api/exams/quiz-1/exam/", body, content_type="application/json")

    def attempt(self, **changes):
        body = {
            "points": 8,
            "max_points": 10,
            "questions": 10,
            "time_limit": 900,
            "time_used": 600,
            "finished_by": "submitted",
            **changes,
        }
        return self.client.post("/api/exams/quiz-1/attempts/", body, content_type="application/json")

    def test_an_exam_has_the_chosen_number_of_distinct_verified_questions(self):
        body = self.start({"count": 8}).json()
        numbers = [question["number"] for question in body["questions"]]
        self.assertEqual(
            (len(numbers), len(set(numbers)), body["pass_percent"], body["groups"]),
            (8, 8, 70, {"case_study": 0, "scenario": 0}),
        )
        self.assertNotIn(13, numbers)

    def test_the_default_size_is_sixty_or_everything_available(self):
        self.assertEqual(len(self.start({}).json()["questions"]), 12)

    def test_bad_sizes_and_weights_are_rejected(self):
        for body in (
            {"count": 0},
            {"count": 13},
            {"count": "5"},
            {"count": 5, "weights": {"99": 1}},
            {"count": 5, "weights": {"1": -1}},
            {"count": 5, "weights": {"1": 0}},
            {"count": 5, "weights": []},
        ):
            self.assertEqual(self.start(body).status_code, 400, body)

    def test_wished_weights_shape_the_exam_and_the_rest_fills_up(self):
        def areas(count, weights):
            body = self.start({"count": count, "weights": weights}).json()
            return sorted(question["area_id"] for question in body["questions"])

        self.assertEqual(areas(6, {"1": 1, "2": 0}), [1] * 6)
        self.assertEqual(areas(8, {"1": 1, "2": 0}), [1] * 6 + [2] * 2)
        self.assertEqual(areas(8, {"1": 1, "2": 1}), [1] * 4 + [2] * 4)

    def test_the_shown_percent_never_reaches_the_pass_mark_unless_the_attempt_passes(self):
        just_below = self.attempt(points=139, max_points=200).json()
        exact = self.attempt(points=7, max_points=10).json()
        self.assertEqual(
            (just_below["percent"], just_below["passed"], exact["percent"], exact["passed"]),
            (69, False, 70, True),
        )

    def test_attempts_are_saved_listed_newest_first_and_deleted(self):
        first = self.attempt().json()
        second = self.attempt(points=6).json()
        self.assertEqual((first["percent"], first["passed"], second["passed"]), (80, True, False))
        listed = self.client.get("/api/exams/quiz-1/attempts/").json()
        self.assertEqual([item["id"] for item in listed], [second["id"], first["id"]])
        self.assertEqual(self.client.delete(f"/api/exams/quiz-1/attempts/{first['id']}/").status_code, 204)
        self.assertEqual(len(self.client.get("/api/exams/quiz-1/attempts/").json()), 1)
        self.assertEqual(self.client.delete("/api/exams/quiz-1/attempts/").status_code, 204)
        self.assertEqual(self.client.get("/api/exams/quiz-1/attempts/").json(), [])

    def test_attempts_are_private_to_their_user(self):
        mine = self.attempt().json()
        self.login(self.make_user("other"))
        self.assertEqual(self.client.get("/api/exams/quiz-1/attempts/").json(), [])
        self.client.delete(f"/api/exams/quiz-1/attempts/{mine['id']}/")
        self.login(self.user)
        self.assertEqual(len(self.client.get("/api/exams/quiz-1/attempts/").json()), 1)

    def test_bad_attempts_are_rejected_and_tracking_off_saves_nothing(self):
        for changes in ({"points": 11}, {"max_points": 0}, {"finished_by": "gave_up"}, {"time_used": -1}):
            self.assertEqual(self.attempt(**changes).status_code, 400, changes)
        self.client.patch(
            "/api/auth/preferences/", json.dumps({"track_progress": False}), content_type="application/json"
        )
        self.assertEqual(self.attempt().status_code, 204)
        self.assertEqual(self.client.get("/api/exams/quiz-1/attempts/").json(), [])

    def test_deleting_an_exam_removes_its_attempts(self):
        self.attempt()
        lifecycle.delete_exam("quiz-1")
        self.add_exam("quiz-1")
        self.assertEqual(self.client.get("/api/exams/quiz-1/attempts/").json(), [])
