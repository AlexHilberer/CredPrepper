import json

from exams.store import questions
from exams.tests.support import StorageTestCase


class QuestionVersionTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.login(self.make_user("boss", "admin"))
        self.area = self.area_id("Compute")
        created = self.client.post(
            "/api/exams/demo-100/questions/", self.body("First text"), content_type="application/json"
        )
        self.assertEqual(created.status_code, 201)
        self.id, self.first = created.json()["id"], created.json()["version"]

    def body(self, stem):
        return {
            "type": "answer_reveal",
            "area_id": self.area,
            "stem": stem,
            "explanation": "",
            "answer_text": "An answer",
            "payload": {},
        }

    def send(self, method, url, data=None, version=None):
        headers = {"HTTP_IF_MATCH": version} if version else {}
        return getattr(self.client, method)(
            url, json.dumps(data) if data is not None else None, content_type="application/json", **headers
        )

    def patch(self, stem, version=None):
        return self.send("patch", f"/api/questions/{self.id}/", self.body(stem), version)

    def test_the_second_of_two_edits_of_the_same_version_is_refused_and_the_first_stays(self):
        saved = self.patch("Person B's text", self.first)
        self.assertEqual(saved.status_code, 200)
        self.assertNotEqual(saved.json()["version"], self.first)
        refused = self.patch("Person A's text", self.first)
        self.assertEqual(refused.status_code, 409)
        self.assertIn("changed by someone else", refused.json()["detail"])
        self.assertEqual(questions.get_question("demo-100", int(self.id.rsplit(".", 1)[1])).stem, "Person B's text")

    def test_the_new_version_can_be_edited_again_and_a_save_without_a_version_still_works(self):
        current = self.patch("Second", self.first).json()["version"]
        self.assertEqual(self.patch("Third", current).status_code, 200)
        self.assertEqual(self.patch("Fourth").status_code, 200)

    def test_verifying_a_question_that_was_edited_meanwhile_is_refused(self):
        self.patch("Edited by someone else", self.first)
        stale = self.send("post", f"/api/questions/{self.id}/verify/", None, self.first)
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.client.get(f"/api/questions/{self.id}/").json()["status"], "Unverified")
        current = self.client.get(f"/api/questions/{self.id}/").json()["version"]
        self.assertEqual(
            self.send("post", f"/api/questions/{self.id}/verify/", None, current).json()["status"], "Verified"
        )

    def test_retiring_and_deleting_a_stale_copy_are_refused(self):
        self.patch("Edited", self.first)
        self.assertEqual(
            self.send(
                "post", f"/api/questions/{self.id}/retire/", {"retired": True, "reason": ""}, self.first
            ).status_code,
            409,
        )
        self.assertEqual(self.send("delete", f"/api/questions/{self.id}/", None, self.first).status_code, 409)
        self.assertIsNone(questions.get_question("demo-100", int(self.id.rsplit(".", 1)[1])).deleted_at or None)

    def test_lists_carry_the_version_too(self):
        listed = self.client.get("/api/exams/demo-100/questions/?page_size=50").json()["results"]
        mine = next(item for item in listed if item["id"] == self.id)
        self.assertEqual(mine["version"], self.first)
