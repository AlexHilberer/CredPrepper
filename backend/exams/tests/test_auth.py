from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

FIXTURES = Path(__file__).parent / "fixtures"


@override_settings(AUTH_MODE="local")
class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.user = get_user_model().objects.create_user("tester", password="secret-password")

    def csrf_client(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/")
        return client, client.cookies["csrftoken"].value

    def test_api_and_media_require_login(self):
        for url in ["/api/providers/", "/api/exams/", "/api/exams/demo-100/", "/api/exams/demo-100/questions/", "/api/auth/me/"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.get("/media/microsoft/demo-100/demo-100.json").status_code, 302)

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/health/").status_code, 200)

    def test_login_with_valid_credentials_starts_a_session(self):
        client, token = self.csrf_client()
        response = client.post("/api/auth/login/", {"username": "tester", "password": "secret-password"}, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.json()["username"], "tester")
        me = client.get("/api/auth/me/").json()
        self.assertEqual((me["username"], me["role"], me["is_admin"], me["maintained_exams"]), ("tester", "user", False, []))
        self.assertEqual(client.get("/api/providers/").status_code, 200)

    def test_login_with_wrong_password_is_rejected(self):
        client, token = self.csrf_client()
        response = client.post("/api/auth/login/", {"username": "tester", "password": "wrong"}, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(client.get("/api/auth/me/").status_code, 403)

    def test_login_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post("/api/auth/login/", {"username": "tester", "password": "secret-password"}, content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_logout_ends_the_session(self):
        client, token = self.csrf_client()
        client.post("/api/auth/login/", {"username": "tester", "password": "secret-password"}, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=token).status_code, 204)
        self.assertEqual(client.get("/api/auth/me/").status_code, 403)
