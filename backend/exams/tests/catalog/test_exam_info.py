import json

from django.core.management import call_command

from exams.catalog.exam_info import InfoError, apply_info, load_info
from exams.store import catalog
from exams.tests.support import StorageTestCase

INFO = {
    "providers": {"microsoft": {"levels": ["Fundamentals", "Associate", "Expert"]}},
    "exams": {
        "demo-100": {
            "level": "Associate",
            "official_url": "https://learn.microsoft.com/demo",
            "description": "About the exam.\n\n**Skills measured**\n- One: 50%",
        }
    },
}


class ExamInfoTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])

    def patch(self, user, path, body):
        self.client.cookies.clear()
        self.login(user)
        return self.client.patch(path, body, content_type="application/json")

    def test_info_fills_provider_levels_and_exam_fields_and_repeats_safely(self):
        self.assertEqual(apply_info(INFO), {"changed": 1, "unchanged": 0, "skipped": 0})
        exam = catalog.get_exam("demo-100")
        self.assertEqual(
            (exam.level, exam.official_url, exam.description.startswith("About")),
            ("Associate", "https://learn.microsoft.com/demo", True),
        )
        self.assertEqual(catalog.get_provider("microsoft").levels, ["Fundamentals", "Associate", "Expert"])
        self.assertEqual(apply_info(INFO), {"changed": 0, "unchanged": 1, "skipped": 0})

    def test_values_set_in_the_app_are_kept_unless_overwriting(self):
        apply_info(INFO)
        exam = catalog.get_exam("demo-100")
        exam.description = "Written by a maintainer."
        catalog.save_exam(exam)
        apply_info(INFO)
        self.assertEqual(catalog.get_exam("demo-100").description, "Written by a maintainer.")
        apply_info(INFO, overwrite=True)
        self.assertTrue(catalog.get_exam("demo-100").description.startswith("About"))

    def test_bad_entries_are_refused_and_unknown_exams_skipped(self):
        apply_info({"providers": INFO["providers"], "exams": {}})
        with self.assertRaisesRegex(InfoError, "not one of"):
            apply_info({"exams": {"demo-100": {"level": "Wizard"}}})
        with self.assertRaisesRegex(InfoError, "https"):
            apply_info({"exams": {"demo-100": {"official_url": "http://x.example"}}})
        self.assertEqual(apply_info({"exams": {"nope": {"level": "Associate"}}})["skipped"], 1)

    def test_the_import_applies_the_shipped_file_without_errors(self):
        call_command("apply_exam_info", stdout=__import__("io").StringIO())

    def test_an_exam_level_must_be_one_of_the_providers_levels(self):
        apply_info({"providers": INFO["providers"]})
        self.assertEqual(self.patch(self.keeper, "/api/exams/demo-100/", {"level": "Wizard"}).status_code, 400)
        response = self.patch(self.keeper, "/api/exams/demo-100/", {"level": "Expert"})
        self.assertEqual(
            (response.status_code, response.json()["level"], catalog.get_exam("demo-100").level),
            (200, "Expert", "Expert"),
        )
        self.assertEqual(self.patch(self.keeper, "/api/exams/demo-100/", {"level": ""}).json()["level"], "")

    def test_admins_rename_reorder_and_remove_provider_levels_and_exams_follow(self):
        apply_info({"providers": INFO["providers"], "exams": {"demo-100": {"level": "Expert"}}})
        body = {
            "levels": [
                {"name": "Beginner", "was": "Fundamentals"},
                {"name": "Associate"},
                {"name": "Senior", "was": "Expert"},
            ]
        }
        response = self.patch(self.admin, "/api/providers/microsoft/", body)
        self.assertEqual((response.status_code, response.json()["levels"]), (200, ["Beginner", "Associate", "Senior"]))
        self.assertEqual(catalog.get_exam("demo-100").level, "Senior")
        self.patch(self.admin, "/api/providers/microsoft/", {"levels": [{"name": "Associate"}]})
        self.assertEqual(
            (catalog.get_provider("microsoft").levels, catalog.get_exam("demo-100").level), (["Associate"], "")
        )

    def test_provider_levels_are_validated_and_admin_only(self):
        self.assertEqual(self.patch(self.keeper, "/api/providers/microsoft/", {"levels": []}).status_code, 403)
        self.assertEqual(
            self.patch(self.admin, "/api/providers/microsoft/", {"levels": [{"name": "A"}, {"name": "a"}]}).status_code,
            400,
        )
        self.assertEqual(
            self.patch(self.admin, "/api/providers/microsoft/", {"levels": [{"name": " "}]}).status_code, 400
        )

    def test_summaries_carry_level_and_levels(self):
        apply_info(INFO)
        self.login(self.keeper)
        listing = self.client.get("/api/providers/microsoft/exams/").json()
        self.assertEqual([item["level"] for item in listing if item["slug"] == "demo-100"], ["Associate"])
        self.assertEqual(
            self.client.get("/api/providers/").json()[0]["levels"], ["Fundamentals", "Associate", "Expert"]
        )
        self.assertEqual(self.client.get("/api/exams/demo-100/").json()["level"], "Associate")


class ShippedExamInfoTests(StorageTestCase):
    def test_every_shipped_entry_is_well_formed(self):
        info = load_info()
        levels = {slug: entry["levels"] for slug, entry in info["providers"].items()}
        for slug, entry in info["exams"].items():
            self.assertTrue(set(entry) <= {"level", "official_url", "description"}, slug)
            self.assertTrue(entry.get("official_url", "https://x").startswith("https://"), slug)
            self.assertTrue(entry.get("description", "x").strip(), slug)
        self.assertIsInstance(json.dumps(info), str)
        self.assertTrue(all(len(names) == len(set(names)) for names in levels.values()))
