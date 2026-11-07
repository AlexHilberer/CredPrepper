from exams.store import questions
from exams.store.records import DEFAULT_PAYLOAD, full_payload
from exams.tests.support import StorageTestCase

CHOICES = {
    "type": "multiple_choice",
    "stem": "Which one?",
    "answer_text": "",
    "payload": {"choices": [{"label": "A", "text": "One"}, {"label": "B", "text": "Two"}], "answers": ["B"]},
}


class FullPayloadTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])

    def test_full_payload_adds_every_missing_key_and_keeps_given_ones(self):
        payload = full_payload({"choices": [{"label": "A", "text": "x"}], "answers": ["A"]})
        self.assertEqual(set(payload), set(DEFAULT_PAYLOAD))
        self.assertEqual(payload["choices"][0]["text"], "x")

    def test_the_api_serves_a_complete_payload_even_for_a_stored_incomplete_one(self):
        question = questions.get_question("demo-100", 1)
        question.payload = {"choices": question.payload["choices"], "answers": question.payload["answers"]}
        questions.save_question(question)
        self.login(self.keeper)
        payload = self.client.get("/api/questions/demo-100.1/").json()["payload"]
        self.assertEqual(set(payload), set(DEFAULT_PAYLOAD))

    def test_an_edit_that_converts_a_question_stores_a_complete_payload(self):
        from exams.questions.question_edits import apply_edits

        apply_edits([{"exam": "demo-100", "number": 3, "set": CHOICES}])
        self.assertEqual(set(questions.get_question("demo-100", 3).payload), set(DEFAULT_PAYLOAD))
