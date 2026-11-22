from exams.store import catalog, questions
from exams.tests.support import StorageTestCase

MC_PAYLOAD = {"choices": [{"text": "Yes"}, {"text": "No"}], "answers": ["B"]}


class PermissionTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.add_exam("other", "OTHER")
        self.area_id_value = self.area_id("Compute")
        self.user = self.make_user("user")
        self.creator = self.make_user("creator")
        self.maintainer = self.make_user("maintainer", "maintainer", ["demo-100"])
        self.outsider = self.make_user("outsider", "maintainer", ["other"])
        self.admin = self.make_user("admin", "admin")
        self.verified = questions.get_question("demo-100", 1)
        self.own = self.add_question(
            "demo-100",
            4,
            type="multiple_choice",
            status="Unverified",
            area_id=self.area_id_value,
            stem="Mine?",
            created_by="creator",
            payload={**MC_PAYLOAD, "choices": [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}]},
        )

    def edit(self, question, **changes):
        body = {
            "type": "multiple_choice",
            "area_id": self.area_id_value,
            "stem": "Edited?",
            "payload": MC_PAYLOAD,
            **changes,
        }
        return self.client.patch(f"/api/questions/{question.id}/", body, content_type="application/json")

    def test_edit_permissions(self):
        cases = [
            (self.user, self.own, 403),
            (self.creator, self.own, 200),
            (self.creator, self.verified, 403),
            (self.outsider, self.verified, 403),
            (self.maintainer, self.verified, 200),
            (self.admin, self.verified, 200),
        ]
        for user, question, status in cases:
            with self.subTest(user=user.username, question=question.number):
                self.login(user)
                self.assertEqual(self.edit(question).status_code, status)

    def test_creator_cannot_edit_after_verification(self):
        self.login(self.maintainer)
        self.client.post(f"/api/questions/{self.own.id}/verify/")
        self.login(self.creator)
        self.assertEqual(self.edit(self.own).status_code, 403)

    def test_an_edit_by_a_maintainer_verifies_the_question(self):
        self.login(self.maintainer)
        response = self.edit(self.own, stem="Better wording?")
        self.assertEqual(
            (response.json()["status"], response.json()["stem"], response.json()["verified_by"]),
            ("Verified", "Better wording?", "maintainer"),
        )
        saved = questions.get_question("demo-100", 4)
        self.assertEqual((saved.updated_by, saved.status, saved.verified_by), ("maintainer", "Verified", "maintainer"))
        self.assertTrue(saved.verified_at)
        self.assertEqual(catalog.get_exam("demo-100").counts["Unverified"], 0)

    def test_an_edit_by_the_creator_leaves_the_question_unverified(self):
        self.login(self.creator)
        response = self.edit(self.own, stem="Clearer?")
        self.assertEqual(
            (response.status_code, response.json()["status"], response.json()["verified_by"]), (200, "Unverified", None)
        )
        self.assertEqual(questions.get_question("demo-100", 4).status, "Unverified")

    def test_a_maintainer_can_set_a_verified_question_back_to_unverified(self):
        for user, status in [(self.user, 403), (self.creator, 403), (self.outsider, 403), (self.maintainer, 200)]:
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(self.client.post(f"/api/questions/{self.verified.id}/unverify/").status_code, status)
        saved = questions.get_question("demo-100", 1)
        self.assertEqual((saved.status, saved.verified_by, saved.verified_at), ("Unverified", "", ""))
        self.assertEqual(catalog.get_exam("demo-100").counts["Unverified"], 2)
        self.login(self.admin)
        self.assertEqual(self.client.post(f"/api/questions/{self.verified.id}/unverify/").status_code, 200)

    def test_edit_is_validated(self):
        self.login(self.admin)
        self.assertIn(
            "payload.answers",
            self.edit(self.verified, payload={"choices": MC_PAYLOAD["choices"], "answers": []}).json(),
        )

    def test_verify_records_who_verified(self):
        for user, status in [(self.creator, 403), (self.outsider, 403), (self.maintainer, 200)]:
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(self.client.post(f"/api/questions/{self.own.id}/verify/").status_code, status)
        saved = questions.get_question("demo-100", 4)
        self.assertEqual((saved.status, saved.verified_by), ("Verified", "maintainer"))
        self.assertTrue(saved.verified_at)

    def test_delete_permissions(self):
        for user, status in [(self.creator, 403), (self.outsider, 403), (self.maintainer, 204)]:
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(self.client.delete(f"/api/questions/{self.own.id}/").status_code, status)
        self.assertTrue(questions.get_question("demo-100", 4).deleted_at)
        self.assertEqual(catalog.get_exam("demo-100").counts["questions"], 3)
        self.assertEqual(self.client.get(f"/api/questions/{self.own.id}/").status_code, 404)

    def test_question_flags_follow_the_rules(self):
        self.login(self.creator)
        results = {q["number"]: q for q in self.client.get("/api/exams/demo-100/questions/").json()["results"]}
        self.assertEqual([results[4][flag] for flag in ("can_edit", "can_delete", "can_verify")], [True, False, False])
        self.assertEqual((results[1]["can_edit"], results[4]["created_by"]), (False, "creator"))
        self.login(self.maintainer)
        flags = self.client.get(f"/api/questions/{self.verified.id}/").json()
        self.assertEqual([flags[flag] for flag in ("can_edit", "can_delete", "can_verify")], [True, True, True])

    def test_exam_details_can_be_edited_by_maintainers_only(self):
        body = {"description": "New **text**", "official_url": "https://learn.microsoft.com/exam"}
        for user, status in [(self.user, 403), (self.outsider, 403), (self.maintainer, 200)]:
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(
                    self.client.patch("/api/exams/demo-100/", body, content_type="application/json").status_code, status
                )
        exam = catalog.get_exam("demo-100")
        self.assertEqual((exam.description, exam.official_url), (body["description"], body["official_url"]))
        self.assertTrue(self.client.get("/api/exams/demo-100/").json()["can_maintain"])
        bad_url = self.client.patch(
            "/api/exams/demo-100/", {"official_url": "not a url"}, content_type="application/json"
        )
        self.assertEqual(bad_url.status_code, 400)

    def test_me_reports_role_and_maintained_exams(self):
        self.login(self.maintainer)
        me = self.client.get("/api/auth/me/").json()
        self.assertEqual(
            (me["username"], me["role"], me["is_admin"], me["maintained_exams"], me["review_count"]),
            ("maintainer", "maintainer", False, ["demo-100"], 1),
        )
        self.login(self.admin)
        self.assertTrue(self.client.get("/api/auth/me/").json()["is_admin"])
