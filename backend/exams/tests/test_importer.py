import json
import shutil
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase

from exams.models import ContextPanel, Exam, Question

FIXTURES = Path(__file__).parent / "fixtures"


class ImportExamsTests(TestCase):
    def import_fixtures(self):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())

    def test_imports_exam_with_questions_and_shared_panel(self):
        self.import_fixtures()
        exam = Exam.objects.get(slug="demo-100")
        self.assertEqual((exam.code, exam.provider.slug, exam.question_count), ("DEMO-100", "microsoft", 3))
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

    def test_null_topic_becomes_empty_string(self):
        self.import_fixtures()
        self.assertEqual(Question.objects.get(number=2).topic, "")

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
