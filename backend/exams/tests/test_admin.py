from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from exams.models import Exam, Provider, Question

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

    def test_admin_can_create_provider_and_exam_with_areas(self):
        response = self.client.post("/admin/exams/provider/add/", {"name": "HashiCorp", "slug": "hashicorp", "website_url": "https://www.hashicorp.com"})
        self.assertEqual(response.status_code, 302)
        provider = Provider.objects.get(slug="hashicorp")
        response = self.client.post("/admin/exams/exam/add/", {
            "provider": str(provider.pk), "code": "TA-003", "slug": "ta-003", "title": "Terraform Associate",
            "official_url": "https://developer.hashicorp.com/certifications", "description": "Infrastructure as code.",
            "areas-TOTAL_FORMS": "2", "areas-INITIAL_FORMS": "0",
            "areas-0-position": "0", "areas-0-name": "Understand IaC",
            "areas-1-position": "1", "areas-1-name": "Terraform basics",
        })
        self.assertEqual(response.status_code, 302)
        exam = Exam.objects.get(slug="ta-003")
        self.assertEqual(list(exam.areas.values_list("name", flat=True)), ["Understand IaC", "Terraform basics"])


class ProviderLogoTests(TestCase):
    def setUp(self):
        self.upload_dir = TemporaryDirectory()
        self.addCleanup(self.upload_dir.cleanup)
        storages = {**settings.STORAGES, "default": {**settings.STORAGES["default"], "OPTIONS": {"location": self.upload_dir.name, "base_url": "/uploads/"}}}
        overrides = override_settings(UPLOAD_ROOT=self.upload_dir.name, STORAGES=storages)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.admin = User.objects.create_superuser("admin", "admin@example.com", "password")

    def test_uploaded_logo_is_served_to_logged_in_users_only(self):
        self.client.force_login(self.admin)
        logo = SimpleUploadedFile("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml")
        self.client.post("/admin/exams/provider/add/", {"name": "HashiCorp", "slug": "hashicorp", "logo": logo})
        logo_url = self.client.get("/api/providers/").json()[0]["logo_url"]
        self.assertTrue(logo_url.startswith("/uploads/providers/logo"), logo_url)
        self.assertEqual(self.client.get(logo_url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(logo_url).status_code, 302)
