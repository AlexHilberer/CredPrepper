from exams.store import catalog
from exams.store.records import Provider
from exams.tests.support import StorageTestCase


class DeletedExamsAreNotReviewedTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        catalog.save_provider(Provider(slug="microsoft", name="Microsoft"))
        self.add_exam("gone", areas=["One"])
        self.add_exam("kept", areas=["One"])
        for slug in ("gone", "kept"):
            self.add_question(slug, 1, status="Unverified", area_id=1)
        self.login(self.make_user("boss", "admin"))

    def review(self, kind="unverified"):
        return self.client.get(f"/api/review/?kind={kind}").json()

    def test_a_deleted_exam_leaves_every_list_and_count(self):
        self.assertEqual((self.review()["count"], self.client.get("/api/auth/me/").json()["review_count"]), (2, 2))
        self.assertEqual(self.client.delete("/api/exams/gone/").status_code, 204)
        listed = self.review()
        self.assertEqual(
            (
                [q["exam_slug"] for q in listed["results"]],
                [e["slug"] for e in listed["exams"]],
                listed["kinds"]["unverified"],
            ),
            (["kept"], ["kept"], 1),
        )
        self.assertEqual(self.review("problems")["count"], 1)
        self.assertEqual(self.client.get("/api/auth/me/").json()["review_count"], 1)

    def test_the_questions_come_back_with_the_exam(self):
        self.client.delete("/api/exams/gone/")
        self.assertEqual(
            self.client.post(
                "/api/admin/deleted/restore/", {"kind": "exam", "id": "gone"}, content_type="application/json"
            ).status_code,
            204,
        )
        self.assertEqual(self.review()["count"], 2)

    def test_a_deleted_provider_takes_its_exams_out_of_the_lists(self):
        self.add_exam("third", provider="other-provider", areas=["One"])
        self.add_question("third", 1, status="Unverified", area_id=1)
        self.assertEqual(self.review()["count"], 3)
        catalog.save_provider(Provider(slug="other-provider", name="Other"))
        self.assertEqual(self.client.delete("/api/providers/other-provider/").status_code, 204)
        self.assertEqual(sorted(q["exam_slug"] for q in self.review()["results"]), ["gone", "kept"])
