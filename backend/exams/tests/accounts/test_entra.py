from unittest.mock import MagicMock, patch

from exams.accounts.local_auth import create_local_user
from exams.store import users as user_store
from exams.tests.support import StorageTestCase

ENTRA = {
    "AUTH_MODE": "entra",
    "ENTRA_TENANT_ID": "tenant",
    "ENTRA_CLIENT_ID": "client",
    "ENTRA_CLIENT_SECRET": "secret",
    "PUBLIC_URL": "https://certprepper.example",
    "ENTRA_ADMIN_EMAILS": ["boss@example.com"],
}
CLAIMS = {"oid": "oid-1", "tid": "tenant", "preferred_username": "Ada@Example.com", "name": "Ada Lovelace"}
LOGIN_URL = "https://login.microsoftonline.com/tenant/oauth2/v2.0/authorize?state=abc"


def fake_client(claims=CLAIMS, **result):
    client = MagicMock()
    client.initiate_auth_code_flow.return_value = {"auth_uri": LOGIN_URL, "state": "abc"}
    client.acquire_token_by_auth_code_flow.return_value = {"id_token_claims": claims, **result} if claims else result
    return client


class EntraLoginTests(StorageTestCase):
    extra_settings = ENTRA

    def sign_in(self, claims=CLAIMS, **result):
        client = fake_client(claims, **result)
        with patch("exams.accounts.entra.build_client", return_value=client):
            self.client.get("/api/auth/entra/login/")
            return self.client.get("/api/auth/entra/callback/?code=x&state=abc"), client

    def test_login_redirects_to_microsoft_with_the_site_callback(self):
        client = fake_client()
        with patch("exams.accounts.entra.build_client", return_value=client):
            response = self.client.get("/api/auth/entra/login/")
        self.assertEqual((response.status_code, response["Location"]), (302, LOGIN_URL))
        self.assertEqual(
            client.initiate_auth_code_flow.call_args.kwargs["redirect_uri"],
            "https://certprepper.example/api/auth/entra/callback/",
        )

    def test_first_sign_in_registers_the_person_as_user(self):
        response, _ = self.sign_in()
        self.assertEqual((response.status_code, response["Location"]), (302, "https://certprepper.example/"))
        user = user_store.get_user("oid-1")
        self.assertEqual(
            (user.role, user.username, user.email, user.display_name, user.entra_oid),
            ("user", "ada@example.com", "ada@example.com", "Ada Lovelace", "oid-1"),
        )
        self.assertEqual(user.password_hash, "")
        me = self.client.get("/api/auth/me/").json()
        self.assertEqual(
            (me["username"], me["display_name"], me["role"], me["is_admin"]),
            ("ada@example.com", "Ada Lovelace", "user", False),
        )

    def test_later_sign_ins_reuse_the_account_and_keep_the_role(self):
        self.sign_in()
        user = user_store.get_user("oid-1")
        user.role = "maintainer"
        user_store.save_user(user)
        self.client.post("/api/auth/logout/", content_type="application/json")
        self.sign_in({**CLAIMS, "name": "Ada King"})
        self.assertEqual(len(user_store.list_users()), 1)
        user = user_store.get_user("oid-1")
        self.assertEqual((user.role, user.display_name), ("maintainer", "Ada King"))

    def test_admin_email_list_grants_admin_but_never_removes_it(self):
        self.sign_in({"oid": "oid-2", "preferred_username": "Boss@example.com"})
        self.assertEqual(self.client.get("/api/auth/me/").json()["role"], "admin")
        with self.settings(ENTRA_ADMIN_EMAILS=[]):
            self.sign_in({"oid": "oid-2", "preferred_username": "boss@example.com"})
        self.assertEqual(user_store.get_user("oid-2").role, "admin")

    def test_admin_oid_list_is_authoritative_and_ignores_emails(self):
        with self.settings(ENTRA_ADMIN_OIDS=["oid-9"]):
            self.sign_in({"oid": "oid-2", "preferred_username": "boss@example.com"})
            self.assertEqual(user_store.get_user("oid-2").role, "user")
            self.client.post("/api/auth/logout/", content_type="application/json")
            self.sign_in({"oid": "OID-9", "preferred_username": "someone@example.com"})
            self.assertEqual(user_store.get_user("OID-9").role, "admin")

    def test_username_clash_falls_back_to_the_object_id(self):
        create_local_user("Ada@Example.com", "x")
        self.sign_in()
        self.assertEqual(user_store.get_user("oid-1").username, "oid-1")

    def test_failed_or_unmatched_sign_ins_do_not_log_in(self):
        response, _ = self.sign_in(None, error="access_denied", error_description="User declined.\r\nTrace ID: 1")
        self.assertIn("auth_error=User+declined.", response["Location"])
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)
        replay = self.client.get("/api/auth/entra/callback/?code=x&state=abc")
        self.assertIn("auth_error=", replay["Location"])
        client = fake_client()
        client.acquire_token_by_auth_code_flow.side_effect = ValueError("state mismatch")
        with patch("exams.accounts.entra.build_client", return_value=client):
            self.client.get("/api/auth/entra/login/")
            mismatch = self.client.get("/api/auth/entra/callback/?code=x&state=evil")
        self.assertIn("auth_error=", mismatch["Location"])
        self.assertEqual(user_store.list_users(), [])

    def test_password_login_is_disabled(self):
        create_local_user("tester", "secret-password")
        response = self.client.post(
            "/api/auth/login/", {"username": "tester", "password": "secret-password"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 403)

    def test_config_reports_the_mode(self):
        self.assertEqual(self.client.get("/api/auth/config/").json(), {"auth_mode": "entra"})


class BothModesTests(StorageTestCase):
    extra_settings = {**ENTRA, "AUTH_MODE": "both"}

    def test_password_and_microsoft_sign_in_both_work(self):
        create_local_user("tester", "secret-password")
        response = self.client.post(
            "/api/auth/login/", {"username": "tester", "password": "secret-password"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        with patch("exams.accounts.entra.build_client", return_value=fake_client()):
            self.assertEqual(self.client.get("/api/auth/entra/login/").status_code, 302)
        self.assertEqual(self.client.get("/api/auth/config/").json(), {"auth_mode": "both"})


class LocalModeTests(StorageTestCase):
    def test_entra_endpoints_do_not_exist_in_local_mode(self):
        for url in ["/api/auth/entra/login/", "/api/auth/entra/callback/"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.client.get("/api/auth/config/").json(), {"auth_mode": "local"})
