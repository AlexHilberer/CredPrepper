from rest_framework.exceptions import ValidationError

from exams.questions.question_validation import validate_submission
from exams.store import catalog
from exams.tests.support import StorageTestCase

BLANK = {"id": "b1", "options": ["fast", "slow"], "answer": "fast"}


class ProseStemTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-900", areas=["Core"])
        self.exam = catalog.get_exam("dp-900")

    def submit(self, **fields):
        data = {"type": "dropdown", "area_id": self.exam.areas[0]["id"], "stem": "", "payload": {"blanks": [BLANK]}}
        data.update(fields)
        return validate_submission(self.exam, [], data)

    def test_a_prose_dropdown_needs_no_separate_question_text(self):
        payload = {"blanks": [BLANK], "template": "{{b1}} is the fastest option.", "templateMode": "prose"}
        self.assertEqual(self.submit(payload=payload)["stem"], "")

    def test_a_dropdown_without_a_template_still_needs_its_question_text(self):
        with self.assertRaises(ValidationError) as caught:
            self.submit()
        self.assertIn("stem", caught.exception.detail)

    def test_a_multiple_choice_question_needs_its_text(self):
        payload = {"choices": [{"text": "a"}, {"text": "b"}], "answers": ["A"]}
        with self.assertRaises(ValidationError) as caught:
            self.submit(type="multiple_choice", payload=payload)
        self.assertIn("stem", caught.exception.detail)
