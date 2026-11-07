import json
import shutil
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import CommandError, call_command

from exams.imports.bank import hash_source, import_exam
from exams.store import catalog, files, questions
from exams.store import panels as panel_store
from exams.tests.support import FIXTURES, StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class ImportExamsTests(StorageTestCase):
    def test_imports_exam_with_questions_and_shared_panel(self):
        self.import_fixtures()
        exam = catalog.get_exam("demo-100")
        self.assertEqual((exam.code, exam.provider), ("DEMO-100", "microsoft"))
        self.assertEqual(len(questions.scan("demo-100")), 3)
        self.assertEqual(len(panel_store.list_panels("demo-100")), 1)
        self.assertEqual(sum(1 for row in questions.scan("demo-100") if row["panel_id"]), 2)
        self.assertEqual(
            exam.counts, {"questions": 3, "Verified": 3, "Unverified": 0, "case_study": 2, "scenario": 0, "retired": 0}
        )

    def test_rewrites_relative_image_links_to_media_urls(self):
        self.import_fixtures()
        question = questions.get_question("demo-100", 1)
        self.assertIn("](/api/media/microsoft/demo-100/images/demo-100-q1.png)", question.stem)
        panel = panel_store.get_panel("demo-100", question.panel_id)
        self.assertIn('src="/api/media/microsoft/demo-100/images/demo-100-cs.png"', panel.html)
        self.assertIn("/api/media/microsoft/demo-100/images/", questions.get_question("demo-100", 3).answer_text)

    def test_reimport_is_idempotent_and_keeps_retired_flag(self):
        self.import_fixtures()
        exam = catalog.get_exam("demo-100")
        exam.is_retired = True
        catalog.save_exam(exam)
        self.import_fixtures()
        self.assertEqual(len(questions.scan("demo-100")), 3)
        self.assertEqual(len(panel_store.list_panels("demo-100")), 1)
        self.assertTrue(catalog.get_exam("demo-100").is_retired)

    def test_topics_become_ordered_areas_and_missing_topic_has_no_area(self):
        self.import_fixtures()
        exam = catalog.get_exam("demo-100")
        self.assertEqual([(area["name"], area["position"]) for area in exam.areas], [("Compute", 0), ("Storage", 1)])
        self.assertEqual(questions.get_question("demo-100", 1).area_id, self.area_id("Compute"))
        self.assertEqual(questions.get_question("demo-100", 2).area_id, 0)

    def test_reimport_keeps_areas_added_by_hand(self):
        self.import_fixtures()
        exam = catalog.get_exam("demo-100")
        exam.areas.append({"id": 9, "name": "Networking", "position": 5})
        catalog.save_exam(exam)
        self.import_fixtures()
        self.assertEqual(
            [area["name"] for area in catalog.get_exam("demo-100").areas], ["Compute", "Storage", "Networking"]
        )

    def test_reimport_keeps_user_questions_and_their_case_study(self):
        self.import_fixtures()
        panel = panel_store.list_panels("demo-100")[0]
        self.add_question(
            "demo-100", 4, stem="Mine", answer_text="Yes", created_by="tester", panel_id=panel.id, panel_kind=panel.kind
        )
        self.import_fixtures()
        mine = questions.get_question("demo-100", 4)
        self.assertEqual((mine.created_by, mine.panel_id), ("tester", panel.id))
        self.assertEqual(len(questions.scan("demo-100")), 4)

    def test_reimport_fails_when_a_user_question_has_an_imported_number(self):
        self.import_fixtures()
        self.change_question("demo-100", 3, created_by="tester")
        with self.assertRaisesMessage(CommandError, "question numbers [3] are already used by user submissions"):
            self.import_fixtures()

    def test_retired_suffix_marks_exam_retired_and_is_stripped_from_title(self):
        with TemporaryDirectory() as data_dir:
            shutil.copytree(FIXTURES, data_dir, dirs_exist_ok=True)
            exam_file = Path(data_dir) / "microsoft" / "demo-100" / "demo-100.json"
            data = json.loads(exam_file.read_text())
            data["exam_title"] = "Demo Exam Retired"
            exam_file.write_text(json.dumps(data))
            call_command("import_exams", data_dir, "--skip-images", stdout=StringIO())
        exam = catalog.get_exam("demo-100")
        self.assertEqual(exam.title, "Demo Exam")
        self.assertTrue(exam.is_retired)

    def test_reimport_keeps_status_changed_in_the_app(self):
        self.import_fixtures()
        self.change_question("demo-100", 2, status="Unverified")
        self.import_fixtures()
        self.assertEqual(questions.get_question("demo-100", 2).status, "Unverified")
        self.assertEqual(questions.get_question("demo-100", 1).status, "Verified")
        self.assertEqual(catalog.get_exam("demo-100").counts["Unverified"], 1)

    def test_reimport_leaves_a_question_verified_by_a_person_untouched(self):
        self.import_fixtures()
        self.change_question(
            "demo-100", 2, stem="Rewritten by a reviewer", verified_by="reviewer", verified_at="2026-11-02T10:00:00Z"
        )
        self.import_fixtures()
        question = questions.get_question("demo-100", 2)
        self.assertEqual((question.stem, question.verified_by), ("Rewritten by a reviewer", "reviewer"))
        self.assertNotEqual(questions.get_question("demo-100", 1).stem, "Rewritten by a reviewer")

    def test_if_empty_imports_into_empty_storage_only(self):
        output = StringIO()
        call_command("import_exams", str(FIXTURES), "--skip-images", "--if-empty", stdout=output)
        self.assertEqual(len(questions.scan("demo-100")), 3)
        self.change_question("demo-100", 1, stem="Edited in the app")
        call_command("import_exams", str(FIXTURES), "--skip-images", "--if-empty", stdout=output)
        self.assertEqual(questions.get_question("demo-100", 1).stem, "Edited in the app")
        self.assertIn("already contains exams", output.getvalue())

    def test_images_are_copied_to_blob_storage_and_served_to_signed_in_users(self):
        with TemporaryDirectory() as data_dir:
            shutil.copytree(FIXTURES, data_dir, dirs_exist_ok=True)
            images = Path(data_dir) / "microsoft" / "demo-100" / "images"
            images.mkdir()
            (images / "demo-100-q1.png").write_bytes(PNG)
            call_command("import_exams", data_dir, stdout=StringIO())
            call_command("import_exams", data_dir, stdout=StringIO())
        self.assertEqual(files.size_of("media", "microsoft/demo-100/images/demo-100-q1.png"), len(PNG))
        url = "/api/media/microsoft/demo-100/images/demo-100-q1.png"
        self.assertEqual(self.client.get(url).status_code, 302)
        self.login(self.make_user("tester"))
        response = self.client.get(url)
        self.assertEqual((b"".join(response.streaming_content), response["Content-Type"]), (PNG, "image/png"))
        self.assertEqual(self.client.get("/api/media/microsoft/demo-100/images/missing.png").status_code, 404)


class UnchangedSourceTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name)
        shutil.copytree(FIXTURES, self.data, dirs_exist_ok=True)
        self.exam_file = self.data / "microsoft" / "demo-100" / "demo-100.json"

    def import_with_images(self):
        return import_exam(self.exam_file)

    def test_the_same_files_are_not_imported_twice_and_the_version_stays(self):
        self.import_with_images()
        version = catalog.get_exam("demo-100").version
        questions.save_question(replace(questions.get_question("demo-100", 1), stem="Kept as it is"))
        with patch("exams.imports.bank.questions.save_questions") as save:
            exam, count = self.import_with_images()
        save.assert_not_called()
        self.assertEqual((catalog.get_exam("demo-100").version, count), (version, 3))
        self.assertEqual(questions.get_question("demo-100", 1).stem, "Kept as it is")

    def test_exam_details_are_still_updated_when_the_questions_are_skipped(self):
        self.import_with_images()
        data = json.loads(self.exam_file.read_text())
        self.exam_file.write_text(json.dumps({**data, "exam_title": "Demo Exam Retired"}))
        self.import_with_images()
        exam = catalog.get_exam("demo-100")
        self.assertEqual((exam.title, exam.is_retired), ("Demo Exam", True))
        self.assertEqual(exam.source_hash, hash_source(self.exam_file.parent))

    def test_a_changed_question_file_or_case_study_is_imported_again(self):
        self.import_with_images()
        first = catalog.get_exam("demo-100").version
        data = json.loads(self.exam_file.read_text())
        data["questions"][0]["explanation"] = "New explanation."
        self.exam_file.write_text(json.dumps(data))
        self.import_with_images()
        self.assertEqual(questions.get_question("demo-100", 1).explanation, "New explanation.")
        second = catalog.get_exam("demo-100").version
        self.assertNotEqual(first, second)
        panel_file = self.exam_file.parent / "case_studies" / "q1.json"
        panel = json.loads(panel_file.read_text())
        panel_file.write_text(json.dumps({**panel, "title": "A new title"}))
        self.import_with_images()
        self.assertNotEqual(catalog.get_exam("demo-100").version, second)
        self.assertEqual([item.title for item in panel_store.list_panels("demo-100")], ["A new title"])

    def test_an_import_without_images_is_never_skipped_later(self):
        call_command("import_exams", str(self.data), "--skip-images", "--skip-info", stdout=StringIO())
        self.assertEqual(catalog.get_exam("demo-100").source_hash, "")
        self.change_question("demo-100", 1, stem="Edited in the app")
        self.import_with_images()
        self.assertNotEqual(questions.get_question("demo-100", 1).stem, "Edited in the app")
