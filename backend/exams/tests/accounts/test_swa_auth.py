import base64
import json

from exams.store import users as user_store
from exams.tests.support import StorageTestCase

TOKEN = "worker-secret-token"


def principal(user_id="abc123", details="Ada@Example.com", provider="aad"):
    body = {
        "identityProvider": provider,
        "userId": user_id,
        "userDetails": details,
        "userRoles": ["anonymous", "authenticated"],
    }
    return {"HTTP_X_MS_CLIENT_PRINCIPAL": base64.b64encode(json.dumps(body).encode()).decode()}


class SwaAuthTests(StorageTestCase):
    extra_settings = {"AUTH_MODE": "azure", "ENTRA_ADMIN_EMAILS": ["boss@example.com"], "EXPORT_SERVICE_TOKEN": TOKEN}

    def me(self, **headers):
        return self.client.get("/api/auth/me/", **headers)

    def test_without_a_principal_nobody_is_signed_in(self):
        self.assertEqual(self.me().status_code, 403)

    def test_the_first_sign_in_registers_the_person_as_user(self):
        response = self.me(**principal())
        self.assertEqual(
            (response.status_code, response.json()["username"], response.json()["role"], response.json()["is_admin"]),
            (200, "ada@example.com", "user", False),
        )
        user = user_store.get_user("swa-abc123")
        self.assertEqual((user.email, user.role), ("ada@example.com", "user"))
        self.assertEqual(len(user_store.list_users()), 1)
        self.me(**principal())
        self.assertEqual(len(user_store.list_users()), 1)

    def test_the_last_activity_is_recorded_but_not_on_every_request(self):
        self.me(**principal())
        first = user_store.get_user("swa-abc123").last_seen_at
        self.assertTrue(first)
        self.me(**principal())
        self.assertEqual(user_store.get_user("swa-abc123").last_seen_at, first)
        user = user_store.get_user("swa-abc123")
        user.last_seen_at = "2020-01-01T00:00:00+00:00"
        user_store.save_user(user)
        self.me(**principal())
        self.assertGreater(user_store.get_user("swa-abc123").last_seen_at, "2021")

    def test_admins_see_when_each_user_was_last_active(self):
        self.me(**principal())
        listing = self.client.get("/api/users/", **principal("boss1", "boss@example.com")).json()
        self.assertEqual(
            {row["username"]: bool(row["last_seen_at"]) for row in listing},
            {"ada@example.com": True, "boss@example.com": True},
        )

    def test_roles_set_by_an_admin_survive_later_sign_ins(self):
        self.me(**principal())
        user = user_store.get_user("swa-abc123")
        user.role, user.maintained_exams = "maintainer", ["demo-100"]
        user_store.save_user(user)
        response = self.me(**principal())
        self.assertEqual((response.json()["role"], response.json()["maintained_exams"]), ("maintainer", ["demo-100"]))

    def test_admin_addresses_become_admin_without_ever_being_demoted(self):
        self.assertEqual(self.me(**principal("boss1", "Boss@example.com")).json()["role"], "admin")
        with self.settings(ENTRA_ADMIN_EMAILS=[]):
            self.assertEqual(self.me(**principal("boss1", "Boss@example.com")).json()["role"], "admin")

    def test_admin_oids_promote_by_user_id_and_override_the_email_list(self):
        with self.settings(ENTRA_ADMIN_OIDS=["abc123"]):
            self.assertEqual(self.me(**principal("boss1", "boss@example.com")).json()["role"], "user")
            self.assertEqual(self.me(**principal("abc123", "ada@example.com")).json()["role"], "admin")

    def test_the_email_list_warns_that_it_is_weaker(self):
        from exams.accounts import admin_promotion

        admin_promotion._warned.clear()
        with self.assertLogs("exams.accounts.admin_promotion", "WARNING") as logs:
            self.me(**principal("boss1", "boss@example.com"))
        self.assertIn("weaker", logs.output[0])

    def test_a_clashing_username_falls_back_to_the_user_id(self):
        self.make_user("ada@example.com")
        self.me(**principal())
        self.assertEqual(user_store.get_user("swa-abc123").username, "swa-abc123")

    def test_other_identity_providers_and_broken_headers_are_ignored(self):
        self.assertEqual(self.me(**principal(provider="github")).status_code, 403)
        self.assertEqual(self.me(HTTP_X_MS_CLIENT_PRINCIPAL="not base64!!").status_code, 403)
        self.assertEqual(self.me(HTTP_X_MS_CLIENT_PRINCIPAL=base64.b64encode(b"[1, 2]").decode()).status_code, 403)
        self.assertEqual(self.me(**principal(details="")).status_code, 403)
        self.assertEqual(user_store.list_users(), [])

    def test_changing_things_needs_the_guard_header_that_cross_site_forms_cannot_send(self):
        body = {"page_size": 10}
        self.me(**principal())
        refused = self.client.patch("/api/auth/preferences/", body, content_type="application/json", **principal())
        self.assertEqual(refused.status_code, 403)
        allowed = self.client.patch(
            "/api/auth/preferences/",
            body,
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="CertPrepper",
            **principal(),
        )
        self.assertEqual((allowed.status_code, allowed.json()["page_size"]), (200, 10))

    def test_people_can_set_their_own_display_name(self):
        headers = {"HTTP_X_REQUESTED_WITH": "CertPrepper", **principal()}
        response = self.client.patch(
            "/api/auth/profile/", {"display_name": "  Ada Lovelace "}, content_type="application/json", **headers
        )
        self.assertEqual((response.status_code, response.json()["display_name"]), (200, "Ada Lovelace"))
        self.assertEqual(user_store.get_user("swa-abc123").display_name, "Ada Lovelace")
        for bad in ["", "   ", "x" * 151, 5]:
            self.assertEqual(
                self.client.patch(
                    "/api/auth/profile/", {"display_name": bad}, content_type="application/json", **headers
                ).status_code,
                400,
            )

    def test_password_login_is_disabled_and_entra_flow_routes_do_not_exist(self):
        self.assertEqual(
            self.client.post(
                "/api/auth/login/", {"username": "x", "password": "y"}, content_type="application/json"
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get("/api/auth/entra/login/").status_code, 404)
        self.assertEqual(self.client.get("/api/auth/config/").json(), {"auth_mode": "azure"})

    def test_the_export_service_token_still_works_without_the_guard_header(self):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {TOKEN}"}
        self.assertEqual(self.client.get("/api/admin/exports/", **headers).status_code, 200)
        self.assertEqual(
            self.client.post(
                "/api/admin/exports/refresh/", {"mode": "outdated"}, content_type="application/json", **headers
            ).status_code,
            202,
        )
        self.assertEqual(
            self.client.patch("/api/exams/demo-100/", {}, content_type="application/json", **headers).status_code, 403
        )


class OtherModesIgnoreThePrincipalTests(StorageTestCase):
    def test_a_principal_header_means_nothing_outside_azure_mode(self):
        self.assertEqual(self.client.get("/api/auth/me/", **principal()).status_code, 403)
