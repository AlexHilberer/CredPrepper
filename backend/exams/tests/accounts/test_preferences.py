from exams.accounts.preferences import DEFAULT_PREFERENCES
from exams.tests.support import StorageTestCase


class PreferenceTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.make_user("tester"))

    def patch(self, body):
        return self.client.patch("/api/auth/preferences/", body, content_type="application/json")

    def test_me_includes_default_preferences(self):
        self.assertEqual(self.client.get("/api/auth/me/").json()["preferences"], DEFAULT_PREFERENCES)

    def test_preferences_are_saved_partially_and_persist(self):
        response = self.patch({"page_size": 10, "reveal_solutions": True})
        self.assertEqual(response.status_code, 200)
        preferences = self.client.get("/api/auth/me/").json()["preferences"]
        self.assertEqual(
            (preferences["page_size"], preferences["reveal_solutions"], preferences["verified_only"]), (10, True, True)
        )

    def test_invalid_preferences_are_rejected(self):
        errors = self.patch(
            {"page_size": 7, "verified_only": "chaos", "reveal_solutions": "yes", "theme": "pink"}
        ).json()
        self.assertEqual(set(errors), {"page_size", "verified_only", "reveal_solutions", "theme"})
        self.assertEqual(self.client.get("/api/auth/me/").json()["preferences"], DEFAULT_PREFERENCES)

    def test_pinned_exams_are_saved_per_user_and_come_back_in_me(self):
        self.assertEqual(self.patch({"pinned_exams": ["az-900", "dp-700"]}).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").json()["preferences"]["pinned_exams"], ["az-900", "dp-700"])
        self.assertEqual(self.patch({"page_size": 10}).json()["pinned_exams"], ["az-900", "dp-700"])
        self.assertEqual(self.patch({"pinned_exams": []}).json()["pinned_exams"], [])

    def test_pinned_exams_must_be_a_short_list_of_different_slugs(self):
        for bad in ("az-900", ["az-900", "az-900"], ["Az 900"], [1], ["x"] * 51, ["../etc"]):
            self.assertIn("pinned_exams", self.patch({"pinned_exams": bad}).json(), bad)

    def test_anonymous_users_cannot_change_preferences(self):
        self.logout()
        self.assertEqual(self.patch({"page_size": 10}).status_code, 403)
