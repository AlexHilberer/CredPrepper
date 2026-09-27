from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from exams.models import Exam, Profile, Question

FIXTURES = Path(__file__).parent / "fixtures"


class StatsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.admin = get_user_model().objects.create_user("boss")
        Profile.objects.filter(user=cls.admin).update(role=Profile.Role.ADMIN)
        cls.writer = get_user_model().objects.create_user("writer")
        exam = Exam.objects.get(slug="demo-100")
        Question.objects.create(exam=exam, number=4, type="answer_reveal", status="Unverified", stem="New?", answer_text="x", created_by=cls.writer)
        Question.objects.filter(number=1).update(verified_by=cls.admin, verified_at=timezone.now())

    def test_admin_sees_statistics(self):
        self.client.force_login(self.admin)
        stats = self.client.get("/api/admin/stats/").json()
        self.assertEqual(stats["users"], {"total": 2, "user": 1, "maintainer": 0, "admin": 1})
        self.assertEqual(stats["questions"], {"total": 4, "verified": 3, "unverified": 1, "imported": 3, "submitted": 1})
        self.assertEqual(len(stats["activity"]), 12)
        this_week = stats["activity"][-1]
        self.assertEqual((this_week["submitted"], this_week["verified"]), (1, 1))
        self.assertEqual(stats["top_contributors"], [{"username": "writer", "name": "writer", "count": 1}])
        self.assertEqual(stats["top_reviewers"], [{"username": "boss", "name": "boss", "count": 1}])
        self.assertEqual(stats["review_queue"], [{"exam": "demo-100", "code": "DEMO-100", "provider": "microsoft", "count": 1}])
        self.assertEqual(stats["providers"], [{"slug": "microsoft", "name": "Microsoft", "exams": 1, "questions": 4}])

    def test_non_admins_cannot_see_statistics(self):
        self.client.force_login(self.writer)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 403)

    def test_me_reports_pending_review_count(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/api/auth/me/").json()["review_count"], 1)
        self.client.force_login(self.writer)
        self.assertEqual(self.client.get("/api/auth/me/").json()["review_count"], 0)
