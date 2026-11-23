from exams.accounts.preferences import preferences_of
from exams.tests.support import StorageTestCase

STUDY = "/api/exams/demo-100/study/"
ATTEMPT = {"points": 1, "max_points": 2, "questions": 2, "time_limit": 0, "time_used": 5, "finished_by": "submitted"}


class TrackingPerModeTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.user = self.make_user("tester")
        self.login(self.user)

    def send(self, method, url, data=None):
        return getattr(self.client, method)(url, data or {}, content_type="application/json")

    def switch(self, **changes):
        self.assertEqual(self.send("patch", "/api/auth/preferences/", changes).status_code, 200)

    def cards(self):
        return self.send(
            "post", STUDY + "results/", {"mode": "cards", "results": [{"number": 1, "correct": 1, "total": 1}]}
        )

    def practice(self):
        return self.send("put", "/api/exams/demo-100/progress/", {"number": 2, "correct": 1, "total": 1})

    def study(self):
        return self.client.get(STUDY).json()

    def test_every_mode_is_remembered_by_default(self):
        self.assertEqual(self.study()["tracking"], {"practice": True, "exam": True, "cards": True})

    def test_the_modes_are_switched_independently(self):
        self.switch(track_practice=False)
        self.cards()
        self.practice()
        self.assertEqual(self.study()["tracking"], {"practice": False, "exam": True, "cards": True})
        self.assertEqual(self.study()["totals"], {"practice": [0, 0, 0], "exam": [0, 0, 0], "cards": [1, 0, 0]})
        self.assertEqual(self.client.get("/api/exams/demo-100/progress/").json()["answered"], 0)
        self.assertEqual(self.send("post", "/api/exams/demo-100/attempts/", ATTEMPT).status_code, 201)

    def test_an_exam_that_is_not_remembered_saves_no_attempt_and_no_results(self):
        self.switch(track_exam=False)
        attempt = {**ATTEMPT, "results": [{"number": 1, "correct": 0, "total": 1}]}
        self.assertEqual(self.send("post", "/api/exams/demo-100/attempts/", attempt).status_code, 204)
        self.assertEqual(self.client.get("/api/exams/demo-100/attempts/").json(), [])
        self.assertEqual(self.study()["boxes"], {})
        self.practice()
        self.assertEqual(self.study()["totals"]["practice"], [1, 0, 0])

    def test_an_older_single_switch_decides_until_a_mode_is_set(self):
        self.user.preferences = {"track_progress": False}
        self.assertEqual(
            {key: preferences_of(self.user)[key] for key in ("track_practice", "track_exam", "track_cards")},
            {"track_practice": False, "track_exam": False, "track_cards": False},
        )
        self.user.preferences = {"track_progress": False, "track_cards": True}
        self.assertEqual(
            (preferences_of(self.user)["track_practice"], preferences_of(self.user)["track_cards"]), (False, True)
        )

    def test_the_old_switch_is_no_longer_accepted(self):
        response = self.send("patch", "/api/auth/preferences/", {"track_progress": False})
        self.assertEqual(response.status_code, 400)
