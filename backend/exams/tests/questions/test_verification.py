import json

from exams.questions import verification
from exams.store import checks
from exams.tests.support import StorageTestCase


class VerificationTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Ingest"])

    def test_the_request_text_carries_the_exam_the_question_and_its_stored_answer(self):
        question = self.add_question("dp-700", 1, stem="Which item copies data?", answer_text="a pipeline")
        text = json.loads(verification.request_text(self.exam(), question))
        self.assertEqual((text["exam"], text["number"], text["stem"]), ("DP-700", 1, "Which item copies data?"))
        self.assertEqual(text["stored_answer"], "a pipeline")

    def exam(self):
        from exams.store import catalog

        return catalog.get_exam("dp-700")

    def test_an_unknown_verdict_becomes_inconclusive_and_sources_are_capped(self):
        raw = {
            "verdict": "banana",
            "explanation": "x",
            "sources": [{"url": f"u{n}", "title": "t", "quote": "q"} for n in range(9)],
        }
        result = verification.normalize(raw)
        self.assertEqual((result["verdict"], len(result["sources"])), ("inconclusive", verification.MAX_SOURCES))

    def test_the_confidence_stays_between_zero_and_one(self):
        self.assertEqual(verification.normalize({"verdict": "ok", "confidence": 7})["confidence"], 1.0)
        self.assertEqual(verification.normalize({"verdict": "ok", "confidence": -2})["confidence"], 0.0)
        self.assertEqual(verification.normalize({"verdict": "ok"})["confidence"], 0.0)

    def test_a_verdict_without_a_source_is_inconclusive(self):
        self.assertEqual(
            verification.normalize({"verdict": "answer_differs", "sources": []})["verdict"], "inconclusive"
        )

    def test_save_result_stores_the_check_with_the_run_and_the_question_hash(self):
        question = self.add_question("dp-700", 1)
        raw = {
            "verdict": "ok",
            "explanation": "fine",
            "sources": [{"url": "u", "title": "t", "quote": "q"}],
            "confidence": 0.9,
        }
        verification.save_result(question, raw, run_id="r1", model="pdf", seconds=2.5)
        stored = checks.get_check("dp-700", 1)
        self.assertEqual((stored.verdict, stored.run_id, stored.model, stored.seconds), ("ok", "r1", "pdf", 2.5))
        self.assertTrue(stored.text_hash)

    def test_pending_skips_checked_retired_and_deleted_questions_and_honours_the_limit(self):
        for number in range(1, 7):
            self.add_question("dp-700", number)
        self.change_question("dp-700", 2, retired=True)
        self.change_question("dp-700", 3, deleted_at="2026-01-01T00:00:00+00:00")
        verification.save_result(
            self.question(1), {"verdict": "ok", "sources": [{"url": "u"}]}, run_id="r", model="m", seconds=1
        )
        self.assertEqual(verification.pending("dp-700"), [4, 5, 6])
        self.assertEqual(verification.pending("dp-700", limit=2), [4, 5])

    def question(self, number):
        from exams.store import questions

        return questions.get_question("dp-700", number)

    def test_a_failed_check_is_kept_but_the_question_stays_pending(self):
        question = self.add_question("dp-700", 1)
        verification.save_result(
            question, {"verdict": "failed", "explanation": "tool error"}, run_id="r", model="m", seconds=1
        )
        self.assertEqual(checks.get_check("dp-700", 1).verdict, "failed")
        self.assertEqual(verification.pending("dp-700"), [1])

    def test_a_changed_question_is_pending_again(self):
        question = self.add_question("dp-700", 1, stem="old")
        verification.save_result(
            question, {"verdict": "ok", "sources": [{"url": "u"}]}, run_id="r", model="m", seconds=1
        )
        self.change_question("dp-700", 1, stem="a different question")
        self.assertEqual(verification.pending("dp-700"), [1])


class PictureTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Ingest"])

    def put(self, name, data=b"png-bytes"):
        from exams.store import files

        files.put("uploads", name, data, "image/png")

    def test_the_pictures_of_a_question_are_read_in_order_with_their_type(self):
        self.put("questions/a.png", b"AAA")
        self.put("questions/b.jpg", b"BBB")
        question = self.add_question(
            "dp-700", 1, stem="See ![one](/api/uploads/questions/a.png) and ![two](/api/uploads/questions/b.jpg)"
        )
        self.assertEqual(verification.pictures(question), [(b"AAA", "image/png"), (b"BBB", "image/jpeg")])

    def test_a_missing_picture_is_skipped_and_a_question_without_pictures_has_none(self):
        question = self.add_question("dp-700", 1, stem="![gone](/api/uploads/questions/none.png)")
        self.assertEqual(verification.pictures(question), [])

    def test_at_most_a_few_pictures_are_returned(self):
        stem = " ".join(f"![p](/api/uploads/questions/p{n}.png)" for n in range(9))
        for n in range(9):
            self.put(f"questions/p{n}.png")
        question = self.add_question("dp-700", 1, stem=stem)
        self.assertEqual(len(verification.pictures(question)), verification.MAX_PICTURES)

    def test_a_huge_picture_is_left_out(self):
        self.put("questions/big.png", b"x" * (verification.MAX_PICTURE_BYTES + 1))
        question = self.add_question("dp-700", 1, stem="![big](/api/uploads/questions/big.png)")
        self.assertEqual(verification.pictures(question), [])
