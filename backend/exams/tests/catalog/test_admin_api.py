from django.core.files.uploadedfile import SimpleUploadedFile

from exams.store import attempts, catalog, files, imports, progress, questions
from exams.store import panels as panel_store
from exams.store import users as user_store
from exams.store.records import Attempt
from exams.tests.support import StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class AdminApiTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.maintainer = self.make_user("keeper", "maintainer")
        self.login(self.admin)

    def exam_body(self, **overrides):
        return {
            "provider": "microsoft",
            "code": "AZ-999",
            "title": "Azure Wizardry",
            "description": "Spells.",
            "official_url": "https://learn.microsoft.com/az-999",
            "areas": ["Plan", "Build"],
            **overrides,
        }

    def patch_user(self, user, body):
        return self.client.patch(f"/api/users/{user.id}/", body, content_type="application/json")

    def test_admin_creates_provider_with_logo(self):
        response = self.client.post(
            "/api/providers/",
            {
                "name": "HashiCorp",
                "website_url": "https://www.hashicorp.com",
                "logo": SimpleUploadedFile("logo.png", PNG),
            },
        )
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
        self.assertEqual(
            (exam.title, exam.provider, [(area["name"], area["position"]) for area in exam.areas]),
            ("Azure Wizardry", "microsoft", [("Plan", 0), ("Build", 1)]),
        )
        self.assertEqual(response.json()["slug"], "az-999")

    def test_exam_rules(self):
        errors = self.client.post(
            "/api/exams/",
            self.exam_body(provider="nope", code="", areas=[], official_url="nah"),
            content_type="application/json",
        ).json()
        self.assertEqual(set(errors), {"provider", "code", "areas", "official_url"})
        duplicate = self.client.post("/api/exams/", self.exam_body(code="DEMO-100"), content_type="application/json")
        self.assertIn("code", duplicate.json())
        repeated_area = self.client.post(
            "/api/exams/", self.exam_body(areas=["Plan", "plan "]), content_type="application/json"
        )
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
        self.assertEqual(
            self.client.patch("/api/users/nobody/", {"role": "user"}, content_type="application/json").status_code, 404
        )

    def test_admin_retires_and_reactivates_exam(self):
        for is_retired in [True, False]:
            response = self.client.patch(
                "/api/exams/demo-100/", {"is_retired": is_retired}, content_type="application/json"
            )
            self.assertEqual((response.status_code, response.json()["is_retired"]), (200, is_retired))
        self.login(self.make_user("keeper2", "maintainer", ["demo-100"]))
        self.assertEqual(
            self.client.patch(
                "/api/exams/demo-100/", {"is_retired": True}, content_type="application/json"
            ).status_code,
            403,
        )
        self.assertFalse(catalog.get_exam("demo-100").is_retired)

    def rename(self, body, slug="demo-100"):
        return self.client.patch(f"/api/exams/{slug}/", body, content_type="application/json")

    def test_admin_renames_an_exam_without_changing_its_address(self):
        before = catalog.get_exam("demo-100")
        response = self.rename({"code": "DEMO-101", "title": "Renamed exam"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["slug"], response.json()["code"], response.json()["title"]), ("demo-100", "DEMO-101", "Renamed exam"))
        after = catalog.get_exam("demo-100")
        self.assertEqual((after.slug, after.code, after.title), ("demo-100", "DEMO-101", "Renamed exam"))
        self.assertNotEqual(after.version, before.version)
        self.assertEqual(len(questions.scan("demo-100")), 3)

    def test_changing_only_the_title_or_only_the_code_keeps_the_other(self):
        code = catalog.get_exam("demo-100").code
        self.assertEqual(self.rename({"title": "Only title"}).status_code, 200)
        self.assertEqual((catalog.get_exam("demo-100").code, catalog.get_exam("demo-100").title), (code, "Only title"))
        self.assertEqual(self.rename({"code": "Only-Code"}).status_code, 200)
        self.assertEqual((catalog.get_exam("demo-100").code, catalog.get_exam("demo-100").title), ("Only-Code", "Only title"))

    def test_an_unchanged_name_does_not_make_the_pdfs_outdated(self):
        exam = catalog.get_exam("demo-100")
        self.assertEqual(self.rename({"code": exam.code, "title": exam.title}).status_code, 200)
        self.assertEqual(catalog.get_exam("demo-100").version, exam.version)

    def test_only_admins_rename_exams(self):
        before = catalog.get_exam("demo-100")
        self.login(self.make_user("keeper3", "maintainer", ["demo-100"]))
        self.assertEqual(self.rename({"title": "Sneaky"}).status_code, 403)
        self.assertEqual(self.rename({"code": "SNEAKY-1"}).status_code, 403)
        self.assertEqual(self.rename({"description": "Allowed for maintainers."}).status_code, 200)
        after = catalog.get_exam("demo-100")
        self.assertEqual((after.code, after.title), (before.code, before.title))

    def test_a_rename_needs_a_name_and_a_code_nobody_else_has(self):
        self.client.post("/api/exams/", self.exam_body(), content_type="application/json")
        self.assertIn("code", self.rename({"code": "az-999"}).json())
        self.assertIn("code", self.rename({"code": "AZ 999"}).json())
        self.assertIn("code", self.rename({"code": "  "}).json())
        self.assertIn("title", self.rename({"title": ""}).json())
        self.assertIn("title", self.rename({"title": "x" * 300}).json())
        self.assertNotEqual(catalog.get_exam("demo-100").code, "az-999")
        self.assertEqual(self.rename({"code": "DEMO-100"}).status_code, 200)
        self.assertEqual(self.rename({"code": "demo-100"}).status_code, 200)

    def test_a_deleted_exam_still_holds_its_code_against_a_rename(self):
        self.client.post("/api/exams/", self.exam_body(), content_type="application/json")
        self.client.delete("/api/exams/az-999/")
        self.assertIn("deleted", " ".join(self.rename({"code": "AZ-999"}).json()["code"]))

    def test_admin_deleting_an_exam_hides_it_and_keeps_its_data(self):
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 204)
        self.assertIsNone(catalog.get_exam("demo-100"))
        self.assertTrue(catalog.get_exam("demo-100", include_deleted=True).deleted_at)
        self.assertEqual((len(questions.scan("demo-100")), len(panel_store.list_panels("demo-100"))), (3, 1))
        self.assertEqual(self.client.get("/api/exams/demo-100/").status_code, 404)
        self.assertNotIn("demo-100", [exam["slug"] for exam in self.client.get("/api/exams/").json()])
        self.assertEqual(self.client.delete("/api/exams/demo-100/").status_code, 404)

    def test_admin_deleting_a_provider_hides_it_with_its_exams_and_keeps_the_logo(self):
        logo = (
            self.client.post("/api/providers/", {"name": "HashiCorp", "logo": SimpleUploadedFile("logo.png", PNG)})
            .json()["logo_url"]
            .removeprefix("/api/uploads/")
        )
        self.client.post(
            "/api/exams/", self.exam_body(provider="hashicorp", code="TA-004"), content_type="application/json"
        )
        self.assertEqual(self.client.delete("/api/providers/hashicorp/").status_code, 204)
        self.assertIsNone(catalog.get_provider("hashicorp"))
        self.assertIsNone(catalog.get_exam("ta-004"))
        self.assertIsNotNone(files.size_of("uploads", logo))
        self.assertEqual(self.client.delete("/api/providers/hashicorp/").status_code, 404)

    def test_non_admins_are_refused(self):
        self.login(self.make_user("keeper3", "maintainer", ["demo-100"]))
        for method, url in [
            ("post", "/api/providers/"),
            ("post", "/api/exams/"),
            ("get", "/api/users/"),
            ("patch", f"/api/users/{self.admin.id}/"),
            ("delete", f"/api/users/{self.maintainer.id}/"),
            ("delete", "/api/exams/demo-100/"),
            ("delete", "/api/providers/microsoft/"),
        ]:
            with self.subTest(url=url):
                self.assertEqual(
                    getattr(self.client, method)(url, {}, content_type="application/json").status_code, 403
                )
        self.assertEqual(self.client.get("/api/providers/").status_code, 200)


class DeleteUserTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.add_exam("other-200", areas=["Plan"])
        self.admin = self.make_user("boss", "admin")
        self.leaver = self.make_user("leaver", "maintainer", ["demo-100"])
        self.stayer = self.make_user("stayer")
        self.login(self.admin)

    def give_data(self, user):
        progress.record_result(user.id, "demo-100", 1, 1, 1)
        for exam in ("demo-100", "other-200"):
            attempts.save_attempt(
                Attempt(
                    exam=exam,
                    user=user.id,
                    id=f"a-{exam}",
                    taken_at="2026-01-01T00:00:00Z",
                    points=1,
                    max_points=2,
                    questions=2,
                    time_limit=60,
                    time_used=30,
                    finished_by="submitted",
                )
            )
        from exams.store import mcp_vault as vault

        vault.put(
            vault.TOKENS,
            vault.digest(user.id),
            {"kind": "access", "client_id": "app", "user": user.id},
            600,
            user=user.id,
            kind="access",
            client="app",
        )

    def delete(self, user):
        return self.client.delete(f"/api/users/{user.id}/")

    def test_deleting_a_person_removes_their_account_progress_history_and_assistants_only(self):
        from exams.store import mcp_vault as vault

        self.give_data(self.leaver)
        self.give_data(self.stayer)
        self.add_question("demo-100", 77, created_by="leaver", verified_by="leaver")
        self.assertEqual(self.delete(self.leaver).status_code, 204)
        self.assertIsNone(user_store.get_user(self.leaver.id))
        self.assertEqual(progress.list_progress(self.leaver.id), [])
        self.assertEqual([attempts.list_attempts(self.leaver.id, exam) for exam in ("demo-100", "other-200")], [[], []])
        self.assertIsNone(vault.fetch(vault.TOKENS, vault.digest(self.leaver.id)))
        self.assertEqual(len(progress.list_progress(self.stayer.id)), 1)
        self.assertEqual(
            [len(attempts.list_attempts(self.stayer.id, exam)) for exam in ("demo-100", "other-200")], [1, 1]
        )
        self.assertIsNotNone(vault.fetch(vault.TOKENS, vault.digest(self.stayer.id)))
        self.assertEqual(
            (questions.get_question("demo-100", 77).created_by, questions.get_question("demo-100", 77).verified_by),
            ("leaver", "leaver"),
        )
        self.assertNotIn(self.leaver.id, [item["id"] for item in self.client.get("/api/users/").json()])

    def test_you_cannot_delete_yourself_and_an_unknown_person_is_a_404(self):
        self.assertEqual(self.delete(self.admin).status_code, 400)
        self.assertIsNotNone(user_store.get_user(self.admin.id))
        self.assertEqual(self.client.delete("/api/users/nobody/").status_code, 404)

    def test_a_person_with_an_import_in_progress_is_kept_until_it_is_done(self):
        imports.create_job(imports.ImportJob(id="j1", user="leaver", kind="pdf", status="processing"))
        busy = self.delete(self.leaver)
        self.assertEqual(busy.status_code, 400)
        self.assertIn("import", busy.json()["detail"])
        imports.update_job("j1", lambda job: setattr(job, "status", "done"))
        self.assertEqual(self.delete(self.leaver).status_code, 204)
        self.assertIsNotNone(imports.get_job("j1"))

    def test_a_deleted_person_is_signed_out_at_once(self):
        self.login(self.leaver)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        user_store.delete_user(self.leaver.id)
        self.assertIn(self.client.get("/api/auth/me/").status_code, (401, 403))
