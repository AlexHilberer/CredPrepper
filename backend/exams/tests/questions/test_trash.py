from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile

from exams.questions import trash
from exams.store import attempts as attempt_store
from exams.store import catalog, files, questions
from exams.store import panels as panel_store
from exams.store import progress as progress_store
from exams.store import users as user_store
from exams.store.records import Attempt
from exams.tests.support import StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class SoftDeleteTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])
        self.login(self.keeper)

    def delete(self, number):
        return self.client.delete(f"/api/questions/demo-100.{number}/")

    def numbers(self):
        return [q["number"] for q in self.client.get("/api/exams/demo-100/questions/?page_size=50").json()["results"]]

    def test_an_admin_can_read_a_deleted_question_and_others_cannot(self):
        self.delete(2)
        self.assertEqual(self.client.get("/api/admin/deleted/questions/demo-100.2/").status_code, 403)
        self.client.cookies.clear()
        self.login(self.admin)
        body = self.client.get("/api/admin/deleted/questions/demo-100.2/").json()
        self.assertEqual((body["number"], body["type"]), (2, questions.get_question("demo-100", 2).type))
        self.assertEqual(self.client.get("/api/admin/deleted/questions/demo-100.1/").status_code, 404)

    def test_a_deleted_question_disappears_everywhere(self):
        self.login(self.keeper)
        self.assertEqual(self.delete(2).status_code, 204)
        row = questions.get_question("demo-100", 2)
        self.assertEqual((bool(row.deleted_at), row.deleted_by), (True, "keeper"))
        self.assertNotIn(2, self.numbers())
        self.assertEqual(self.client.get("/api/questions/demo-100.2/").status_code, 404)
        self.assertEqual(catalog.get_exam("demo-100").counts["questions"], 2)
        self.assertEqual(self.client.get("/api/exams/demo-100/").json()["question_count"], 2)
        self.assertNotIn(2, [q["question"]["number"] for q in self.client.get("/api/questions/browse/?preset=problems").json()["results"]])
        self.assertEqual(self.client.get("/api/exams/demo-100/progress/").json()["total"], 2)
        self.assertEqual(
            len(
                self.client.post("/api/exams/demo-100/exam/", {"count": 2}, content_type="application/json").json()[
                    "questions"
                ]
            ),
            2,
        )

    def test_a_deleted_number_is_never_reused(self):
        self.delete(3)
        self.assertEqual(questions.next_number("demo-100"), 4)

    def test_a_delete_marks_the_pdfs_outdated(self):
        before = catalog.get_exam("demo-100").version
        self.delete(1)
        self.assertNotEqual(catalog.get_exam("demo-100").version, before)

    def test_a_re_import_keeps_a_deleted_question_deleted(self):
        self.delete(2)
        self.import_fixtures()
        self.assertNotIn(2, self.numbers())
        self.assertTrue(questions.get_question("demo-100", 2).deleted_at)

    def test_an_exam_with_a_deleted_question_still_lists_the_rest(self):
        self.delete(2)
        self.assertEqual(self.numbers(), [1, 3])


class TrashTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])
        self.login(self.admin)

    def post(self, path, kind, item_id):
        return self.client.post(
            f"/api/admin/deleted/{path}/", {"kind": kind, "id": item_id}, content_type="application/json"
        )

    def listing(self):
        return self.client.get("/api/admin/deleted/").json()

    def test_deleted_items_are_listed_for_admins_only(self):
        self.client.delete("/api/questions/demo-100.2/")
        body = self.listing()
        self.assertEqual([(item["id"], item["exam_code"]) for item in body["questions"]], [("demo-100.2", "DEMO-100")])
        self.assertEqual((body["exams"], body["providers"]), ([], []))
        for user in (self.make_user("plain"), self.keeper):
            self.login(user)
            self.assertEqual(self.client.get("/api/admin/deleted/").status_code, 403)
            self.assertEqual(self.post("restore", "question", "demo-100.2").status_code, 403)
            self.assertEqual(self.post("purge", "question", "demo-100.2").status_code, 403)

    def test_a_long_deleted_list_says_how_many_there_are(self):
        for number in (1, 2, 3):
            self.client.delete(f"/api/questions/demo-100.{number}/")
        self.assertEqual(self.listing()["questions_total"], 3)
        with mock.patch.object(trash, "LISTED_QUESTIONS", 2):
            body = self.listing()
        self.assertEqual((len(body["questions"]), body["questions_total"]), (2, 3))

    def test_a_question_can_be_restored(self):
        self.client.delete("/api/questions/demo-100.2/")
        self.assertEqual(self.post("restore", "question", "demo-100.2").status_code, 204)
        self.assertEqual(self.client.get("/api/questions/demo-100.2/").status_code, 200)
        self.assertEqual((catalog.get_exam("demo-100").counts["questions"], self.listing()["questions"]), (3, []))

    def test_purging_a_question_removes_it_and_what_points_at_it(self):
        image = SimpleUploadedFile("pic.png", PNG)
        url = self.client.post("/api/uploads/", {"image": image}).json()["url"]
        shared = self.client.post("/api/uploads/", {"image": SimpleUploadedFile("shared.png", PNG)}).json()["url"]
        for number, link in ((2, url), (2, shared), (1, shared)):
            question = questions.get_question("demo-100", number)
            question.stem += f" ![]({link})"
            questions.save_question(question)
        progress_store.save_progress(
            progress_store.Progress(user="u1", exam="demo-100", results={"2": [1, 1], "1": [1, 1]}, last_number=2)
        )
        self.client.delete("/api/questions/demo-100.2/")
        self.assertEqual(self.post("purge", "question", "demo-100.2").status_code, 204)
        self.assertIsNone(questions.get_question("demo-100", 2))
        saved = progress_store.get_progress("u1", "demo-100")
        self.assertEqual((saved.results, saved.last_number), ({"1": [1, 1]}, 0))
        self.assertIsNone(files.size_of("uploads", url.removeprefix("/api/uploads/")))
        self.assertIsNotNone(files.size_of("uploads", shared.removeprefix("/api/uploads/")))

    def test_only_deleted_items_can_be_restored_or_purged(self):
        self.assertEqual(self.post("purge", "question", "demo-100.2").status_code, 404)
        self.assertEqual(self.post("restore", "exam", "demo-100").status_code, 404)
        self.assertEqual(self.post("purge", "provider", "microsoft").status_code, 404)
        self.assertEqual(self.post("purge", "thing", "x").status_code, 400)
        self.assertEqual(
            self.client.post("/api/admin/deleted/purge/", {}, content_type="application/json").status_code, 400
        )
        self.assertIsNotNone(questions.get_question("demo-100", 2))

    def test_an_exam_is_restored_with_its_questions(self):
        self.client.delete("/api/exams/demo-100/")
        body = self.listing()
        self.assertEqual([(item["slug"], item["question_count"]) for item in body["exams"]], [("demo-100", 3)])
        self.assertEqual(self.post("restore", "exam", "demo-100").status_code, 204)
        self.assertEqual(len(self.client.get("/api/exams/demo-100/questions/").json()["results"]), 3)

    def test_purging_an_exam_removes_everything_that_points_at_it(self):
        self.import_fixtures()
        files.put("media", "microsoft/demo-100/images/a.png", PNG, "image/png")
        files.put("exports", "microsoft/demo-100/key.pdf", b"%PDF", "application/pdf")
        progress_store.save_progress(progress_store.Progress(user="u1", exam="demo-100", results={"1": [1, 1]}))
        attempt_store.save_attempt(
            Attempt(
                user="u1",
                exam="demo-100",
                id="1",
                taken_at="x",
                points=1,
                max_points=2,
                questions=1,
                time_limit=60,
                time_used=5,
                finished_by="submitted",
            )
        )
        self.client.delete("/api/exams/demo-100/")
        self.assertEqual(self.post("purge", "exam", "demo-100").status_code, 204)
        self.assertIsNone(catalog.get_exam("demo-100", include_deleted=True))
        self.assertEqual(
            (questions.scan("demo-100", include_deleted=True), panel_store.list_panels("demo-100")), ([], [])
        )
        self.assertEqual(progress_store.get_progress("u1", "demo-100").results, {})
        self.assertEqual(attempt_store.list_attempts("u1", "demo-100"), [])
        self.assertEqual(
            (
                files.size_of("media", "microsoft/demo-100/images/a.png"),
                files.size_of("exports", "microsoft/demo-100/key.pdf"),
            ),
            (None, None),
        )
        self.assertNotIn("demo-100", user_store.get_user(self.keeper.id).maintained_exams)

    def test_a_provider_comes_back_with_the_exams_deleted_with_it_and_not_with_earlier_ones(self):
        self.add_exam("early-1")
        self.client.delete("/api/exams/early-1/")
        self.client.delete("/api/providers/microsoft/")
        body = self.listing()
        self.assertEqual(
            ([item["slug"] for item in body["providers"]], [item["slug"] for item in body["exams"]]),
            (["microsoft"], ["early-1"]),
        )
        self.assertEqual(self.client.get("/api/exams/").json(), [])
        self.assertEqual(self.post("restore", "exam", "demo-100").status_code, 400)
        self.assertEqual(self.post("restore", "provider", "microsoft").status_code, 204)
        self.assertEqual([exam["slug"] for exam in self.client.get("/api/exams/").json()], ["demo-100"])
        self.assertIsNotNone(catalog.get_exam("early-1", include_deleted=True).deleted_at)

    def test_purging_a_provider_removes_its_exams_and_logo(self):
        logo = (
            self.client.post("/api/providers/", {"name": "HashiCorp", "logo": SimpleUploadedFile("logo.png", PNG)})
            .json()["logo_url"]
            .removeprefix("/api/uploads/")
        )
        self.client.post(
            "/api/exams/",
            {"provider": "hashicorp", "code": "TA-004", "title": "T", "areas": ["A"]},
            content_type="application/json",
        )
        self.client.delete("/api/providers/hashicorp/")
        self.assertEqual(self.post("purge", "provider", "hashicorp").status_code, 204)
        self.assertIsNone(catalog.get_provider("hashicorp", include_deleted=True))
        self.assertIsNone(catalog.get_exam("ta-004", include_deleted=True))
        self.assertIsNone(files.size_of("uploads", logo))

    def test_a_deleted_exam_stays_deleted_through_an_import_and_its_code_stays_taken(self):
        self.client.delete("/api/exams/demo-100/")
        self.import_fixtures()
        self.assertIsNone(catalog.get_exam("demo-100"))
        self.assertTrue(catalog.get_exam("demo-100", include_deleted=True).deleted_at)
        response = self.client.post(
            "/api/exams/",
            {"provider": "microsoft", "code": "DEMO-100", "title": "T", "areas": ["A"]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
