import json
import shutil
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase

from exams.models import Area, ContextPanel, Exam, Question

FIXTURES = Path(__file__).parent / "fixtures"


class ImportExamsTests(TestCase):
    def import_fixtures(self):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())

    def test_imports_exam_with_questions_and_shared_panel(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        self.assertEqual((exam.code, exam.provider.slug), ("DEMO-100", "microsoft"))
        self.assertEqual(exam.questions.count(), 3)
        self.assertEqual(ContextPanel.objects.count(), 1)
        self.assertEqual(exam.questions.filter(panel__isnull=False).count(), 2)

    def test_rewrites_relative_image_links_to_media_urls(self):
        self.import_fixtures()
        question = Question.objects.get(number=1)
        self.assertIn("](/media/microsoft/demo-100/images/demo-100-q1.png)", question.stem)
        self.assertIn('src="/media/microsoft/demo-100/images/demo-100-cs.png"', question.panel.html)
        self.assertIn("/media/microsoft/demo-100/images/", Question.objects.get(number=3).answer_text)

    def test_reimport_is_idempotent_and_keeps_retired_flag(self):
        self.import_fixtures()
        Exam.objects.filter(slug="demo-100").update(is_retired=True)
        self.import_fixtures()
        self.assertEqual(Question.objects.count(), 3)
        self.assertEqual(ContextPanel.objects.count(), 1)
        self.assertTrue(Exam.objects.get(slug="demo-100").is_retired)

    def test_topics_become_ordered_areas_and_missing_topic_has_no_area(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        self.assertEqual(list(exam.areas.values_list("name", "position")), [("Compute", 0), ("Storage", 1)])
        self.assertEqual(Question.objects.get(number=1).area.name, "Compute")
        self.assertIsNone(Question.objects.get(number=2).area)

    def test_reimport_keeps_areas_added_in_admin(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        Area.objects.create(exam=exam, name="Networking", position=5)
        self.import_fixtures()
        self.assertEqual(list(exam.areas.values_list("name", flat=True)), ["Compute", "Storage", "Networking"])

    def test_reimport_keeps_user_questions_and_their_case_study(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        user = get_user_model().objects.create_user("tester")
        panel = ContextPanel.objects.get(exam=exam)
        Question.objects.create(exam=exam, number=4, type="answer_reveal", stem="Mine", answer_text="Yes", created_by=user, panel=panel)
        self.import_fixtures()
        user_question = Question.objects.get(created_by=user)
        self.assertEqual((user_question.number, user_question.panel_id), (4, panel.id))
        self.assertEqual(exam.questions.count(), 4)

    def test_reimport_fails_when_a_user_question_has_an_imported_number(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        Question.objects.filter(number=3).update(created_by=get_user_model().objects.create_user("tester"))
        with self.assertRaisesMessage(CommandError, "question numbers [3] are already used by user submissions"):
            self.import_fixtures()

    def test_retired_suffix_marks_exam_retired_and_is_stripped_from_title(self):
        with TemporaryDirectory() as data_dir:
            shutil.copytree(FIXTURES, data_dir, dirs_exist_ok=True)
            exam_file = Path(data_dir) / "microsoft" / "demo-100" / "demo-100.json"
            data = json.loads(exam_file.read_text())
            data["exam_title"] = "Demo Exam Retired"
            exam_file.write_text(json.dumps(data))
            call_command("import_exams", data_dir, stdout=StringIO())
        exam = Exam.objects.get(slug="demo-100")
        self.assertEqual(exam.title, "Demo Exam")
        self.assertTrue(exam.is_retired)

    def test_reimport_keeps_status_set_in_admin(self):
        self.import_fixtures()
        Question.objects.filter(number=2).update(status=Question.Status.UNVERIFIED)
        self.import_fixtures()
        self.assertEqual(Question.objects.get(number=2).status, Question.Status.UNVERIFIED)
        self.assertEqual(Question.objects.get(number=1).status, Question.Status.VERIFIED)

    def test_if_empty_imports_into_an_empty_database_only(self):
        output = StringIO()
        call_command("import_exams", str(FIXTURES), "--if-empty", stdout=output)
        self.assertEqual(Question.objects.count(), 3)
        Question.objects.filter(number=1).update(stem="Edited in the app")
        call_command("import_exams", str(FIXTURES), "--if-empty", stdout=output)
        self.assertEqual(Question.objects.get(number=1).stem, "Edited in the app")
        self.assertIn("already contains exams", output.getvalue())
