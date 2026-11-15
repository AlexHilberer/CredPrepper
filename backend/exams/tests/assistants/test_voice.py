import json
from unittest import mock

from exams.ai import llm
from exams.store import progress as progress_store
from exams.tests.support import StorageTestCase

CHOICES = [{"label": "A", "text": "Blob storage"}, {"label": "B", "text": "Queue storage"}]
PAYLOAD = {"choices": CHOICES, "answers": ["A"]}


def fake_model(system, parts, schema):
    asked = json.loads(parts[0]["text"])
    said = asked["person_said"].lower()
    if said == "what did i just ask":
        last = asked["conversation"][-1]["content"] if asked["conversation"] else "nothing"
        return {"intent": "chat", "answer_json": "", "reply": f"You heard: {last}"}
    if said == "i give up":
        return {"intent": "give_up", "answer_json": "", "reply": ""}
    if said.startswith("answer "):
        return {"intent": "answer", "answer_json": json.dumps([said.split()[1].upper()]), "reply": ""}
    if said in ("repeat", "skip", "stop"):
        return {"intent": said, "answer_json": "", "reply": ""}
    return {"intent": "chat", "answer_json": "", "reply": "Which letter?"}


class VoiceTurnTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("az-1", code="AZ-1", areas=["Storage"])
        self.add_question(
            "az-1",
            1,
            type="multiple_choice",
            payload=PAYLOAD,
            stem="Which service stores blobs?",
            explanation="Blob storage stores blobs.",
            area_id=1,
            status="Verified",
        )
        self.add_question(
            "az-1",
            2,
            type="multiple_choice",
            payload=PAYLOAD,
            stem="Second question?",
            explanation="Because.",
            area_id=1,
            status="Verified",
        )
        self.admin = self.make_user("root", role="admin")
        self.login(self.admin)
        patches = [mock.patch.object(llm, "FAKE_HANDLER", fake_model), self.settings(FOUNDRY_ENDPOINT="fake")]
        for patch in patches:
            patch.__enter__()
            self.addCleanup(patch.__exit__, None, None, None)

    def turn(self, **data):
        return self.client.post("/api/voice/turn/", {"exam": "AZ-1", **data}, content_type="application/json")

    def start(self):
        return self.turn().json()

    def test_only_admins_may_use_it(self):
        self.login(self.make_user("ann"))
        self.assertEqual(self.turn().status_code, 403)

    def test_starting_reads_one_question_without_its_answer(self):
        first = self.start()
        self.assertFalse(first["finished"])
        self.assertIn("A. Blob storage", first["say"])
        self.assertIn("Give the letter", first["say"])
        self.assertNotIn("stores blobs.", first["say"])
        self.assertTrue(first["token"])

    def test_a_spoken_answer_is_checked_saved_and_followed_by_the_next_question(self):
        first = self.start()
        number = 1 if "blobs" in first["say"] else 2
        right = self.turn(token=first["token"], utterance="answer a").json()
        self.assertTrue(right["say"].startswith("Correct."))
        self.assertEqual(progress_store.get_progress(self.admin.id, "az-1").results[str(number)], [1, 1])
        wrong = self.turn(token=right["token"], utterance="answer b").json()
        self.assertIn("Not quite. The correct answer is A, Blob storage.", wrong["say"])

    def test_repeat_skip_stop_and_unclear_speech_keep_the_session_sensible(self):
        first = self.start()
        self.assertEqual(self.turn(token=first["token"], command="repeat").json()["say"], first["say"])
        self.assertEqual(self.turn(token=first["token"], utterance="repeat").json()["token"], first["token"])
        unclear = self.turn(token=first["token"], utterance="hmm what").json()
        self.assertEqual((unclear["say"], unclear["token"]), ("Which letter?", first["token"]))
        skipped = self.turn(token=first["token"], command="skip").json()
        self.assertTrue(skipped["say"].startswith("Skipping."))
        self.assertNotEqual(skipped["token"], first["token"])
        stopped = self.turn(token=skipped["token"], utterance="stop").json()
        self.assertEqual((stopped["finished"], stopped["token"]), (True, None))

    def test_the_model_gets_the_recent_conversation_and_can_just_talk(self):
        first = self.start()
        history = [{"role": "assistant", "content": first["say"]}, {"role": "user", "content": "hello"}]
        reply = self.turn(token=first["token"], utterance="what did I just ask", history=history).json()
        self.assertEqual(reply["token"], first["token"])
        self.assertEqual(reply["say"], "You heard: hello")
        long = [{"role": "user", "content": "x" * 5000}] * 30
        self.assertEqual(self.turn(token=first["token"], utterance="hmm", history=long).status_code, 200)

    def test_giving_up_reveals_the_answer_and_counts_as_missed(self):
        first = self.start()
        number = 1 if "blobs" in first["say"] else 2
        said = self.turn(token=first["token"], utterance="I give up").json()["say"]
        self.assertTrue(said.startswith("No problem. The correct answer is A, Blob storage."))
        self.assertEqual(progress_store.get_progress(self.admin.id, "az-1").results[str(number)], [0, 1])

    def test_a_malformed_history_is_a_400(self):
        token = self.start()["token"]
        for bad in ("text", [{"role": "system", "content": "x"}], [{"role": "user"}], [1]):
            self.assertEqual(self.turn(token=token, utterance="hi", history=bad).status_code, 400)

    def test_the_session_ends_when_nothing_is_left(self):
        token = self.start()["token"]
        for _ in range(2):
            token = self.turn(token=token, utterance="answer a").json()["token"]
        self.assertIsNone(token)

    def test_bad_input_and_model_failures_are_clean_errors(self):
        self.assertEqual(self.client.post("/api/voice/turn/", {}, content_type="application/json").status_code, 400)
        self.assertEqual(self.turn(command="explode").status_code, 400)
        self.assertEqual(self.turn(utterance="x" * 2000).status_code, 400)
        self.assertEqual(self.turn(exam="nope").status_code, 400)
        self.assertEqual(self.turn(token="forged", utterance="answer a").status_code, 400)
        with mock.patch.object(llm, "FAKE_HANDLER", None):
            failed = self.turn(token=self.start()["token"], utterance="answer a")
        self.assertEqual((failed.status_code, failed.json()["detail"]), (502, "The voice model did not answer. Try again."))
