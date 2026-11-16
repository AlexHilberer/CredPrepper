from unittest.mock import patch

from exams.catalog import area_views
from exams.store import catalog, questions
from exams.tests.support import StorageTestCase


class AreaTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("quiz-1", areas=("Compute", "Network"))
        self.add_question("quiz-1", 1, area_id=1)
        self.add_question("quiz-1", 2, area_id=2, status="Unverified")
        self.add_question("quiz-1", 3, area_id=0)
        self.add_question("quiz-1", 4, area_id=0)
        self.admin = self.make_user("boss", "admin")
        self.login(self.admin)

    def put(self, areas):
        return self.client.put("/api/exams/quiz-1/areas/", {"areas": areas}, content_type="application/json")

    def assign(self, body):
        return self.client.post("/api/exams/quiz-1/questions/area/", body, content_type="application/json")

    def test_the_summary_counts_questions_per_area_and_without_one(self):
        body = self.client.get("/api/exams/quiz-1/areas/").json()
        self.assertEqual(
            body,
            {
                "areas": [{"id": 1, "name": "Compute", "count": 1}, {"id": 2, "name": "Network", "count": 1}],
                "without_area": 2,
            },
        )

    def test_renaming_and_reordering_keep_the_questions_in_their_areas(self):
        body = self.put([{"id": 2, "name": "Networking"}, {"id": 1, "name": "Compute"}]).json()
        self.assertEqual(
            [(area["id"], area["name"], area["count"]) for area in body["areas"]],
            [(2, "Networking", 1), (1, "Compute", 1)],
        )
        self.assertEqual(
            [(area["id"], area["position"]) for area in catalog.get_exam("quiz-1").areas], [(2, 0), (1, 1)]
        )
        self.assertEqual(questions.get_question("quiz-1", 2).area_id, 2)

    def test_new_areas_get_fresh_ids(self):
        body = self.put([{"id": 1, "name": "Compute"}, {"id": 2, "name": "Network"}, {"name": "Security"}]).json()
        self.assertEqual([area["id"] for area in body["areas"]], [1, 2, 3])

    def test_removing_an_area_leaves_its_questions_without_one(self):
        before = catalog.get_exam("quiz-1").version
        body = self.put([{"id": 1, "name": "Compute"}]).json()
        self.assertEqual((body["without_area"], len(body["areas"])), (3, 1))
        self.assertEqual(questions.get_question("quiz-1", 2).area_id, 0)
        self.assertEqual(questions.get_question("quiz-1", 2).status, "Unverified")
        self.assertNotEqual(catalog.get_exam("quiz-1").version, before)

    def racing_save(self, times):
        real, left = questions.save_question, [times]

        def save(question):
            if left[0] > 0:
                left[0] -= 1
                rival = questions.get_question("quiz-1", 2)
                rival.status = "Verified"
                real(rival)
            return real(question)

        return patch.object(area_views.questions, "save_question", side_effect=save)

    def test_a_question_edited_during_an_area_removal_keeps_the_edit_and_still_leaves_the_area(self):
        with self.racing_save(1):
            body = self.put([{"id": 1, "name": "Compute"}]).json()
        saved = questions.get_question("quiz-1", 2)
        self.assertEqual((saved.area_id, saved.status, "skipped" in body), (0, "Verified", False))

    def test_a_question_that_keeps_changing_is_skipped_and_reported(self):
        with self.racing_save(2):
            body = self.put([{"id": 1, "name": "Compute"}]).json()
        saved = questions.get_question("quiz-1", 2)
        self.assertEqual((body["skipped"], saved.area_id, saved.status), ([2], 2, "Verified"))

    def test_bad_area_lists_are_rejected(self):
        for areas in (
            [],
            "Compute",
            [{"name": " "}],
            [{"name": "A"}, {"name": "a"}],
            [{"id": 9, "name": "Ghost"}],
            [{"id": 1, "name": "A"}, {"id": 1, "name": "B"}],
            [{"id": "1", "name": "A"}],
            [{"name": "x" * 256}],
            [5],
        ):
            self.assertEqual(self.put(areas).status_code, 400, areas)
        self.assertEqual(len(catalog.get_exam("quiz-1").areas), 2)

    def test_a_question_without_an_area_can_be_given_one_without_losing_its_status(self):
        self.change_question("quiz-1", 3, status="Verified")
        before = catalog.get_exam("quiz-1").version
        self.assertEqual(self.assign({"number": 3, "area_id": 1}).json(), {"number": 3, "area_id": 1})
        self.assertEqual(
            (questions.get_question("quiz-1", 3).area_id, questions.get_question("quiz-1", 3).status), (1, "Verified")
        )
        self.assertNotEqual(catalog.get_exam("quiz-1").version, before)
        self.assertEqual(self.client.get("/api/exams/quiz-1/areas/").json()["without_area"], 1)

    def test_bad_assignments_are_rejected(self):
        for body in (
            {"number": 3, "area_id": 9},
            {"number": 3, "area_id": 0},
            {"number": 99, "area_id": 1},
            {"number": "3", "area_id": 1},
            {"area_id": 1},
            {"number": 3},
        ):
            self.assertEqual(self.assign(body).status_code, 400, body)
        self.assertEqual(questions.get_question("quiz-1", 3).area_id, 0)

    def test_maintainers_of_the_exam_may_rename_add_and_reorder_areas_but_not_remove_one(self):
        self.login(self.make_user("keeper", "maintainer", maintained=["quiz-1"]))
        self.assertEqual(self.assign({"number": 3, "area_id": 2}).status_code, 200)
        self.assertEqual(self.client.get("/api/exams/quiz-1/areas/").status_code, 200)
        renamed = self.put([{"id": 2, "name": "Networking"}, {"id": 1, "name": "Compute"}, {"name": "Security"}])
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual([area["name"] for area in renamed.json()["areas"]], ["Networking", "Compute", "Security"])
        removal = self.put([{"id": 1, "name": "Compute"}])
        self.assertEqual(removal.status_code, 403)
        self.assertEqual(len(catalog.get_exam("quiz-1").areas), 3)
        self.login(self.make_user("elsewhere", "maintainer", maintained=["other"]))
        self.assertEqual(self.put([{"id": 1, "name": "X"}, {"id": 2, "name": "Y"}]).status_code, 403)
        self.assertEqual(self.client.get("/api/exams/quiz-1/areas/").status_code, 403)
        self.login(self.make_user("keeper2", "maintainer", maintained=["quiz-1"]))
        self.login(self.make_user("elsewhere", "maintainer", maintained=["other"]))
        self.assertEqual(self.assign({"number": 4, "area_id": 2}).status_code, 403)
        self.login(self.make_user("plain"))
        self.assertEqual(self.assign({"number": 4, "area_id": 2}).status_code, 403)
        self.assertEqual(self.client.get("/api/exams/quiz-1/areas/").status_code, 403)
        self.assertEqual(questions.get_question("quiz-1", 4).area_id, 0)
