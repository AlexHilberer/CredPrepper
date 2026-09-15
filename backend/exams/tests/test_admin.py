from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from exams.models import Exam, Question

FIXTURES = Path(__file__).parent / "fixtures"


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.admin = User.objects.create_superuser("admin", "admin@example.com", "password")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_admin_lists_load(self):
        for url in ["/admin/exams/exam/", "/admin/exams/question/", "/admin/exams/question/?status__exact=Verified"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_question_status_can_be_changed_from_the_list(self):
        question = Question.objects.get(number=1)
        response = self.client.post("/admin/exams/question/", {
            "form-TOTAL_FORMS": "3", "form-INITIAL_FORMS": "3",
            **{f"form-{index}-id": str(pk) for index, pk in enumerate(Question.objects.order_by("exam", "number").values_list("pk", flat=True))},
            **{f"form-{index}-status": "Verified" for index in range(3)},
            "form-0-status": "Unverified",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        question.refresh_from_db()
        self.assertEqual(question.status, Question.Status.UNVERIFIED)

    def test_exam_can_be_retired_from_the_list(self):
        exam = Exam.objects.get(slug="demo-100")
        response = self.client.post("/admin/exams/exam/", {
            "form-TOTAL_FORMS": "1", "form-INITIAL_FORMS": "1",
            "form-0-id": str(exam.pk), "form-0-is_retired": "on", "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        exam.refresh_from_db()
        self.assertTrue(exam.is_retired)
