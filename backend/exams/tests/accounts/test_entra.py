from exams.accounts import entra
from exams.tests.support import StorageTestCase


class EntraClaimsTests(StorageTestCase):
    def test_email_prefers_the_email_claim_and_is_lowercase(self):
        self.assertEqual(entra.email_of({"email": "Ada@Example.com", "preferred_username": "x"}), "ada@example.com")

    def test_email_falls_back_to_the_user_principal_name(self):
        self.assertEqual(entra.email_of({"preferred_username": "Ada@Example.com"}), "ada@example.com")


class LocalModeTests(StorageTestCase):
    def test_local_mode_has_no_microsoft_sign_in(self):
        self.assertEqual(self.client.get("/api/auth/entra/login/").status_code, 404)
        self.assertEqual(self.client.get("/api/auth/config/").json(), {"auth_mode": "local"})
