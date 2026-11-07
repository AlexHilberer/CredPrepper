from exams.store.records import now_iso
from exams.tests.support import StorageTestCase


class StatsTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.writer = self.make_user("writer", display_name="Wanda Writer")
        self.add_question("demo-100", 4, status="Unverified", stem="New?", created_by="writer")
        self.change_question("demo-100", 1, verified_by="boss", verified_at=now_iso())

    def test_admin_sees_statistics(self):
        self.login(self.admin)
        stats = self.client.get("/api/admin/stats/").json()
        self.assertEqual(stats["users"], {"total": 2, "user": 1, "maintainer": 0, "admin": 1})
        self.assertEqual(
            stats["questions"], {"total": 4, "verified": 3, "unverified": 1, "imported": 3, "submitted": 1}
        )
        self.assertEqual(len(stats["activity"]), 12)
        this_week = stats["activity"][-1]
        self.assertEqual((this_week["submitted"], this_week["verified"]), (1, 1))
        self.assertEqual(stats["top_contributors"], [{"username": "writer", "name": "Wanda Writer", "count": 1}])
        self.assertEqual(stats["top_reviewers"], [{"username": "boss", "name": "boss", "count": 1}])
        self.assertEqual(
            stats["review_queue"], [{"exam": "demo-100", "code": "DEMO-100", "provider": "microsoft", "count": 1}]
        )
        self.assertEqual(stats["providers"], [{"slug": "microsoft", "name": "Microsoft", "exams": 1, "questions": 4}])

    def test_non_admins_cannot_see_statistics(self):
        self.login(self.writer)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 403)

    def test_me_reports_pending_review_count(self):
        self.login(self.admin)
        self.assertEqual(self.client.get("/api/auth/me/").json()["review_count"], 1)
        self.login(self.writer)
        self.assertEqual(self.client.get("/api/auth/me/").json()["review_count"], 0)
