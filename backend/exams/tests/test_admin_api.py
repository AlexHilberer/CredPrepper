from django.core.files.uploadedfile import SimpleUploadedFile

from exams.store import catalog, files, panels as panel_store, questions, users as user_store

from .support import StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class AdminApiTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.maintainer = self.make_user("keeper", "maintainer")
        self.login(self.admin)

    def exam_body(self, **overrides):
        return {"provider": "microsoft", "code": "AZ-999", "title": "Azure Wizardry", "description": "Spells.", "official_url": "https://learn.microsoft.com/az-999", "areas": ["Plan", "Build"], **overrides}

    def patch_user(self, user, body):
        return self.client.patch(f"/api/users/{user.id}/", body, content_type="application/json")

    def test_admin_creates_provider_with_logo(self):
        response = self.client.post("/api/providers/", {"name": "HashiCorp", "website_url": "https://www.hashicorp.com", "logo": SimpleUploadedFile("logo.png", PNG)})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["slug"], "hashicorp")
        self.assertRegex(response.json()["logo_url"], r"^/api/uploads/providers/[0-9a-f]{32}\.png$")
        self.assertEqual(files.size_of("uploads", catalog.get_provider("hashicorp").logo), len(PNG))

    def test_provider_rules(self):
        self.assertEqual(self.client.post("/api/providers/", {"name": "Microsoft"}).status_code, 400)
        self.assertEqual(self.client.post("/api/providers/", {"name": " "}).status_code, 400)
        svg = SimpleUploadedFile("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>")
        self.assertIn("logo", self.client.post("/api/providers/", {"name": "Evil", "logo": svg}).json())

    def test_admin_creates_exam_with_areas(self):
        response = self.client.post("/api/exams/", self.exam_body(), content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)
        exam = catalog.get_exam("az-999")
        self.assertEqual((exam.title, exam.provider, [(area["name"], area["position"]) for area in exam.areas]), ("Azure Wizardry", "microsoft", [("Plan", 0), ("Build", 1)]))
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
        response = self.patch_user(self.maintainer, {"role": "maintainer", "maintained_exams": ["demo-100"]})
        self.assertEqual(response.json()["maintained_exams"], ["demo-100"])
        self.assertEqual(user_store.get_user(self.maintainer.id).maintained_exams, ["demo-100"])

    def test_user_update_rules(self):
        self.assertIn("maintained_exams", self.patch_user(self.maintainer, {"maintained_exams": ["nope"]}).json())
        self.assertIn("role", self.patch_user(self.maintainer, {"role": "king"}).json())
        self.assertEqual(self.patch_user(self.admin, {"role": "user"}).status_code, 400)
        self.assertEqual(self.client.patch("/api/users/nobody/", {"role": "user"}, content_type="application/json").status_code, 404)

    def test_admin_retires_and_reactivates_exam(self):
        for is_retired in [True, False]:
            response = self.client.patch("/api/exams/demo-100/", {"is_retired": is_retired}, content_type="application/json")
            self.assertEqual((response.status_code, response.json()["is_retired"]), (200, is_retired))
        self.login(self.make_user("keeper2", "maintainer", ["demo-100"]))
        self.assertEqual(self.client.patch("/api/exams/demo-100/", {"is_retired": True}, content_type="application/json").status_code, 403)
        self.assertFalse(catalog.get_exam("demo-100").is_retired)

    def test_admin_deleting_an_exam_hides_it_and_keeps_its_data(self):
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 204)
        self.assertIsNone(catalog.get_exam("demo-100"))
        self.assertTrue(catalog.get_exam("demo-100", include_deleted=True).deleted_at)
        self.assertEqual((len(questions.scan("demo-100")), len(panel_store.list_panels("demo-100"))), (3, 1))
        self.assertEqual(self.client.get("/api/exams/demo-100/").status_code, 404)
        self.assertNotIn("demo-100", [exam["slug"] for exam in self.client.get("/api/exams/").json()])
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 404)

    def test_admin_deleting_a_provider_hides_it_with_its_exams_and_keeps_the_logo(self):
        logo = self.client.post("/api/providers/", {"name": "HashiCorp", "logo": SimpleUploadedFile("logo.png", PNG)}).json()["logo_url"].removeprefix("/api/uploads/")
        self.client.post("/api/exams/", self.exam_body(provider="hashicorp", code="TA-004"), content_type="application/json")
        self.assertEqual(self.client.delete("/api/providers/hashicorp/").status_code, 204)
        self.assertIsNone(catalog.get_provider("hashicorp"))
        self.assertIsNone(catalog.get_exam("ta-004"))
        self.assertIsNotNone(files.size_of("uploads", logo))
        self.assertEqual(self.client.delete("/api/providers/hashicorp/").status_code, 404)

    def test_non_admins_are_refused(self):
        self.login(self.make_user("keeper3", "maintainer", ["demo-100"]))
        for method, url in [("post", "/api/providers/"), ("post", "/api/exams/"), ("get", "/api/users/"), ("patch", f"/api/users/{self.admin.id}/"),
                            ("delete", "/api/exams/demo-100/"), ("delete", "/api/providers/microsoft/")]:
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, method)(url, {}, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.get("/api/providers/").status_code, 200)
