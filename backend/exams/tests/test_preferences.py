from django.contrib.auth import get_user_model
from django.test import TestCase

from exams.preferences import DEFAULT_PREFERENCES


class PreferenceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("tester")
        self.client.force_login(self.user)

    def patch(self, body):
        return self.client.patch("/api/auth/preferences/", body, content_type="application/json")

    def test_me_includes_default_preferences(self):
        self.assertEqual(self.client.get("/api/auth/me/").json()["preferences"], DEFAULT_PREFERENCES)
        self.assertEqual((DEFAULT_PREFERENCES["case_studies"], DEFAULT_PREFERENCES["scenarios"]), ("appendix", "inline"))

    def test_preferences_are_saved_partially_and_persist(self):
        response = self.patch({"page_size": 10, "solutions": True})
        self.assertEqual(response.status_code, 200)
        preferences = self.client.get("/api/auth/me/").json()["preferences"]
        self.assertEqual((preferences["page_size"], preferences["solutions"], preferences["verified_only"]), (10, True, True))

    def test_invalid_preferences_are_rejected(self):
        errors = self.patch({"page_size": 7, "order": "chaos", "solutions": "yes", "theme": "pink"}).json()
        self.assertEqual(set(errors), {"page_size", "order", "solutions", "theme"})
        self.assertEqual(self.client.get("/api/auth/me/").json()["preferences"], DEFAULT_PREFERENCES)

    def test_anonymous_users_cannot_change_preferences(self):
        self.client.logout()
        self.assertEqual(self.patch({"page_size": 10}).status_code, 403)
