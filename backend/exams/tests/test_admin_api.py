from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from exams.models import Exam, Profile, Provider, Question

FIXTURES = Path(__file__).parent / "fixtures"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def make_user(username, role):
    user = get_user_model().objects.create_user(username)
    Profile.objects.filter(user=user).update(role=role)
    return user


class AdminApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.admin = make_user("boss", Profile.Role.ADMIN)
        cls.maintainer = make_user("keeper", Profile.Role.MAINTAINER)

    def setUp(self):
        upload_dir = TemporaryDirectory()
        self.addCleanup(upload_dir.cleanup)
        storages = {**settings.STORAGES, "default": {**settings.STORAGES["default"], "OPTIONS": {"location": upload_dir.name, "base_url": "/uploads/"}}}
        overrides = override_settings(UPLOAD_ROOT=upload_dir.name, STORAGES=storages)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.client.force_login(self.admin)

    def exam_body(self, **overrides):
        return {"provider": "microsoft", "code": "AZ-999", "title": "Azure Wizardry", "description": "Spells.", "official_url": "https://learn.microsoft.com/az-999", "areas": ["Plan", "Build"], **overrides}

    def test_admin_creates_provider_with_logo(self):
        response = self.client.post("/api/providers/", {"name": "HashiCorp", "website_url": "https://www.hashicorp.com", "logo": SimpleUploadedFile("logo.png", PNG)})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["slug"], "hashicorp")
        self.assertRegex(response.json()["logo_url"], r"^/uploads/providers/[0-9a-f]{32}\.png$")

    def test_provider_rules(self):
        self.assertEqual(self.client.post("/api/providers/", {"name": "Microsoft"}).status_code, 400)
        self.assertEqual(self.client.post("/api/providers/", {"name": " "}).status_code, 400)
        svg = SimpleUploadedFile("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>")
        self.assertIn("logo", self.client.post("/api/providers/", {"name": "Evil", "logo": svg}).json())

    def test_admin_creates_exam_with_areas(self):
        response = self.client.post("/api/exams/", self.exam_body(), content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)
        exam = Exam.objects.get(slug="az-999")
        self.assertEqual((exam.title, exam.provider.slug, list(exam.areas.values_list("name", "position"))), ("Azure Wizardry", "microsoft", [("Plan", 0), ("Build", 1)]))
        self.assertEqual(response.json()["slug"], "az-999")

    def test_exam_rules(self):
        errors = self.client.post("/api/exams/", self.exam_body(provider="nope", code="", areas=[], official_url="nah"), content_type="application/json").json()
        self.assertEqual(set(errors), {"provider", "code", "areas", "official_url"})
        duplicate = self.client.post("/api/exams/", self.exam_body(code="DEMO-100"), content_type="application/json")
        self.assertIn("code", duplicate.json())
        repeated_area = self.client.post("/api/exams/", self.exam_body(areas=["Plan", "plan "]), content_type="application/json")
        self.assertIn("areas", repeated_area.json())

    def test_admin_lists_users_and_assigns_maintainers(self):
        users = {user["username"]: user for user in self.client.get("/api/users/").json()}
        self.assertEqual(users["keeper"]["role"], "maintainer")
        response = self.client.patch(f"/api/users/{self.maintainer.id}/", {"role": "maintainer", "maintained_exams": ["demo-100"]}, content_type="application/json")
        self.assertEqual(response.json()["maintained_exams"], ["demo-100"])
        self.assertEqual(list(self.maintainer.maintained_exams.values_list("slug", flat=True)), ["demo-100"])

    def test_user_update_rules(self):
        self.assertIn("maintained_exams", self.client.patch(f"/api/users/{self.maintainer.id}/", {"maintained_exams": ["nope"]}, content_type="application/json").json())
        self.assertIn("role", self.client.patch(f"/api/users/{self.maintainer.id}/", {"role": "king"}, content_type="application/json").json())
        self.assertEqual(self.client.patch(f"/api/users/{self.admin.id}/", {"role": "user"}, content_type="application/json").status_code, 400)

    def test_admin_retires_and_reactivates_exam(self):
        for is_retired in [True, False]:
            response = self.client.patch("/api/exams/demo-100/", {"is_retired": is_retired}, content_type="application/json")
            self.assertEqual((response.status_code, response.json()["is_retired"]), (200, is_retired))
        self.client.force_login(self.maintainer)
        self.maintainer.maintained_exams.add(Exam.objects.get(slug="demo-100"))
        self.assertEqual(self.client.patch("/api/exams/demo-100/", {"is_retired": True}, content_type="application/json").status_code, 403)
        self.assertFalse(Exam.objects.get(slug="demo-100").is_retired)

    def test_admin_deletes_exam_with_its_questions(self):
        exam = Exam.objects.get(slug="demo-100")
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 204)
        self.assertFalse(Exam.objects.filter(slug="demo-100").exists())
        self.assertFalse(Question.objects.filter(exam_id=exam.id).exists())
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 404)

    def test_admin_deletes_provider_with_its_exams(self):
        logo = self.client.post("/api/providers/", {"name": "HashiCorp", "logo": SimpleUploadedFile("logo.png", PNG)}).json()["logo_url"]
        self.client.post("/api/exams/", self.exam_body(provider="hashicorp", code="TA-004"), content_type="application/json")
        stored = Path(settings.UPLOAD_ROOT) / logo.removeprefix("/uploads/")
        self.assertTrue(stored.exists())
        self.assertEqual(self.client.delete("/api/providers/hashicorp/").status_code, 204)
        self.assertFalse(Provider.objects.filter(slug="hashicorp").exists())
        self.assertFalse(Exam.objects.filter(slug="ta-004").exists())
        self.assertFalse(stored.exists())

    def test_non_admins_are_refused(self):
        self.client.force_login(self.maintainer)
        self.maintainer.maintained_exams.add(Exam.objects.get(slug="demo-100"))
        for method, url in [("post", "/api/providers/"), ("post", "/api/exams/"), ("get", "/api/users/"), ("patch", f"/api/users/{self.admin.id}/"),
                            ("delete", "/api/exams/demo-100/"), ("delete", "/api/providers/microsoft/")]:
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, method)(url, {}, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.get("/api/providers/").status_code, 200)
