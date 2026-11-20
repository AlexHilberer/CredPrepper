import json
from unittest import mock

from django.test import override_settings

from exams.ai import budget, llm
from exams.assistants.question_helper import turn as question_helper
from exams.questions.schema.strict import to_strict
from exams.store import files
from exams.tests.support import StorageTestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
CHOICE = to_strict(
    {
        "type": "choice",
        "text": "Which service stores blobs?",
        "choices": [{"text": "Blob Storage", "correct": True}, {"text": "Queue Storage"}],
    }
)


def answer(reply="Done.", question=None, area="", keep_picture=False):
    return {"reply": reply, "updates": [question] if question else [], "area": area, "keep_picture": keep_picture}


@override_settings(FOUNDRY_ENDPOINT="fake")
class QuestionHelperTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("quiz-1", areas=("Compute", "Storage"))
        self.login(self.make_user("ann"))
        files.put("uploads", "questions/shot.png", PNG, "image/png")
        self.calls = []

    def post(self, handler, **body):
        def fake(system, parts, schema):
            self.calls.append((system, parts))
            return handler(system, parts, schema)

        with mock.patch.object(llm, "FAKE_HANDLER", fake):
            return self.client.post("/api/exams/quiz-1/helper/turn/", body, content_type="application/json")

    def test_signed_out_visitors_are_refused(self):
        self.logout()
        self.assertEqual(self.post(lambda *args: answer(), message="hi").status_code, 403)

    def test_a_text_turn_without_a_change_returns_only_a_reply(self):
        response = self.post(lambda *args: answer("It looks right."), message="is this right?", draft={}, history=[])
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["reply"], response.json()["question"]), ("It looks right.", None))
        self.assertGreater(response.json()["tokens"], 0)

    def test_a_pasted_picture_becomes_a_question_in_the_editors_shape(self):
        response = self.post(
            lambda *args: answer("I made a multiple choice question.", CHOICE, area="storage"),
            message="",
            images=["/api/uploads/questions/shot.png"],
            draft={},
            history=[],
        )
        question = response.json()["question"]
        self.assertEqual((question["type"], question["stem"]), ("multiple_choice", "Which service stores blobs?"))
        self.assertEqual(question["payload"]["answers"], ["A"])
        self.assertEqual(
            [choice["text"] for choice in question["payload"]["choices"]], ["Blob Storage", "Queue Storage"]
        )
        self.assertEqual(question["area_id"], 2)
        self.assertTrue(any(part["type"] == "image_url" for part in self.calls[0][1]))

    def test_the_picture_stays_in_the_question_when_the_model_says_so(self):
        response = self.post(
            lambda *args: answer("Kept the exhibit.", CHOICE, keep_picture=True),
            images=["/api/uploads/questions/shot.png"],
        )
        self.assertTrue(response.json()["question"]["stem"].endswith("![Exhibit](/api/uploads/questions/shot.png)"))

    def test_the_draft_and_the_conversation_reach_the_model(self):
        draft = {
            "type": "multiple_choice",
            "stem": "Old stem",
            "payload": {"choices": [{"label": "A", "text": "x"}], "answers": ["A"]},
        }
        history = [{"role": "user", "content": "first message"}, {"role": "assistant", "content": "first answer"}]
        self.post(lambda *args: answer(), message="the answer is wrong", draft=draft, history=history)
        text = self.calls[0][1][0]["text"]
        self.assertIn("Old stem", text)
        self.assertIn("Person: first message", text)
        self.assertIn("Assistant: first answer", text)
        self.assertIn("the answer is wrong", text)
        self.assertIn("quiz-1".upper(), text.upper())

    def test_history_and_message_are_capped(self):
        long_history = [{"role": "user", "content": f"turn {number} " + "x" * 5000} for number in range(40)]
        self.post(lambda *args: answer(), message="hello", history=long_history)
        text = self.calls[0][1][0]["text"]
        self.assertNotIn("turn 0 ", text)
        self.assertIn("turn 39 ", text)
        self.assertLess(len(text), 20 * 2100 + 3000)
        too_long = self.post(lambda *args: answer(), message="x" * (question_helper.MAX_MESSAGE_CHARS + 1))
        self.assertEqual(too_long.status_code, 400)

    def test_an_invalid_proposal_is_sent_back_once_and_then_applied(self):
        broken = to_strict({"type": "choice", "text": "Which?", "choices": [{"text": "only one", "correct": True}]})
        replies = iter([answer("first try", broken), answer("fixed", CHOICE)])
        response = self.post(lambda *args: next(replies), message="make it a question")
        self.assertEqual(
            (response.json()["reply"], response.json()["question"]["stem"]), ("fixed", "Which service stores blobs?")
        )
        self.assertIn("fails these checks", self.calls[1][1][-1]["text"])

    def test_a_proposal_that_stays_invalid_changes_nothing_and_says_why(self):
        broken = to_strict({"type": "choice", "text": "Which?", "choices": [{"text": "only one", "correct": True}]})
        response = self.post(lambda *args: answer("here you go", broken), message="make it a question")
        self.assertIsNone(response.json()["question"])
        self.assertIn("nothing was changed", response.json()["reply"])
        self.assertEqual(len(self.calls), 2)

    def test_a_failing_proposal_is_not_sent_back_when_the_time_is_nearly_up(self):
        broken = to_strict({"type": "choice", "text": "Which?", "choices": [{"text": "only one", "correct": True}]})
        clock = iter([1000.0, 1000.0, 1000.0 + question_helper.TOTAL_SECONDS, 1000.0 + question_helper.TOTAL_SECONDS])
        with mock.patch.object(question_helper, "time", mock.Mock(monotonic=lambda: next(clock))):
            response = self.post(lambda *args: answer("here you go", broken), message="make it a question")
        self.assertEqual(len(self.calls), 1)
        self.assertIsNone(response.json()["question"])
        self.assertIn("nothing was changed", response.json()["reply"])

    def test_the_model_call_gets_one_attempt_and_the_rest_of_the_time_budget(self):
        seen = {}
        real = llm.chat

        def spy(*args, **kwargs):
            seen.update(kwargs)
            return real(*args, **kwargs)

        with mock.patch.object(llm, "chat", spy):
            self.post(lambda *args: answer(), message="hi")
        self.assertEqual(seen["attempts"], 1)
        self.assertLessEqual(seen["timeout"], question_helper.TOTAL_SECONDS)
        self.assertGreater(seen["timeout"], question_helper.TOTAL_SECONDS - 5)

    def test_the_rules_say_to_work_on_the_one_question_the_person_names(self):
        self.post(lambda *args: answer(), message="hi")
        self.assertIn("work only on the one question the person asks about", self.calls[0][0])

    def post_new_exam(self, handler, **body):
        def fake(system, parts, schema):
            self.calls.append((system, parts))
            return handler(system, parts, schema)

        with mock.patch.object(llm, "FAKE_HANDLER", fake):
            return self.client.post("/api/helper/turn/", body, content_type="application/json")

    def test_an_import_that_creates_a_new_exam_sends_its_area_names(self):
        response = self.post_new_exam(
            lambda *args: answer("Made it.", CHOICE, area="Storage"),
            message="make a question",
            areas=["Compute", " Storage "],
            exam_label="NEW-1",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["question"]["area_id"], 2)
        text = self.calls[0][1][0]["text"]
        self.assertIn("NEW-1", text)
        self.assertIn('"Compute", "Storage"', text)

    def test_a_new_exam_without_usable_area_names_is_refused(self):
        for areas in (None, [], "Compute", [1, 2], ["", "x"], ["x" * 300], ["a"] * 61):
            response = self.post_new_exam(lambda *args: answer(), message="hi", areas=areas)
            self.assertEqual(response.status_code, 400, areas)

    def test_the_new_exam_route_still_needs_a_signed_in_person(self):
        self.logout()
        self.assertEqual(self.post_new_exam(lambda *args: answer(), message="hi", areas=["Compute"]).status_code, 403)

    def test_pictures_must_be_uploads_that_exist_and_are_images(self):
        files.put("uploads", "questions/note.txt", b"not an image", "text/plain")
        for link in [
            "https://example.com/a.png",
            "/api/uploads/../secrets.png",
            "/api/uploads/questions/none.png",
            "/api/uploads/questions/note.txt",
        ]:
            self.assertEqual(self.post(lambda *args: answer(), images=[link]).status_code, 400, link)
        too_many = ["/api/uploads/questions/shot.png"] * (question_helper.MAX_IMAGES + 1)
        self.assertEqual(self.post(lambda *args: answer(), images=too_many).status_code, 400)

    def test_an_empty_message_without_pictures_is_refused(self):
        self.assertEqual(self.post(lambda *args: answer(), message="   ").status_code, 400)

    def test_a_model_failure_is_a_503_with_a_plain_message(self):
        def broken(*args):
            raise llm.LlmError("the model is down")

        response = self.post(broken, message="hello")
        self.assertEqual(response.status_code, 503)
        self.assertIn("could not answer", response.json()["detail"])

    def test_a_used_up_model_budget_is_a_503_that_says_so(self):
        def refused(*args):
            raise budget.BudgetExhausted()

        response = self.post(refused, message="hello")
        self.assertEqual(response.status_code, 503)
        self.assertIn("continues automatically on", response.json()["detail"])

    def test_the_system_prompt_has_the_converter_rules_and_the_untrusted_data_rule(self):
        self.post(lambda *args: answer(), message="hi")
        system = self.calls[0][0]
        self.assertIn("six fixed shapes", system)
        self.assertIn("untrusted", system.lower())
        self.assertEqual(
            json.loads(json.dumps(question_helper.SCHEMA))["required"], ["reply", "updates", "area", "keep_picture"]
        )
