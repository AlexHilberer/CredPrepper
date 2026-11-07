from django.core.management import call_command
from django.test import SimpleTestCase

from exams.questions.question_edits import EditError, apply_edits, load_edits
from exams.questions.question_validation import VALIDATORS, Errors
from exams.store import catalog, questions
from exams.tests.support import StorageTestCase

CHOICES = {
    "type": "multiple_choice",
    "stem": "Which report? ![x](images/a.png)",
    "answer_text": "",
    "payload": {"choices": [{"label": "A", "text": "One"}, {"label": "B", "text": "Two"}], "answers": ["B"]},
}


class ApplyEditsTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()  # demo-100: question 3 is a reveal question, question 2 has no area
        self.admin = self.make_user("boss", "admin")

    def apply(self, *entries):
        return apply_edits(list(entries))

    def test_a_reveal_question_becomes_multiple_choice_and_needs_a_new_review(self):
        self.assertEqual(
            self.apply({"exam": "demo-100", "number": 3, "set": CHOICES}), {"changed": 1, "unchanged": 0, "skipped": 0}
        )
        question = questions.get_question("demo-100", 3)
        self.assertEqual(
            (question.type, question.status, question.updated_by), ("multiple_choice", "Unverified", "question-edits")
        )
        self.assertEqual(question.payload["answers"], ["B"])
        self.assertIn("(/api/media/microsoft/demo-100/images/a.png)", question.stem)
        self.assertEqual(catalog.get_exam("demo-100").counts["Unverified"], 1)

    def test_repeating_the_edits_changes_nothing_and_keeps_a_later_verification(self):
        entry = {"exam": "demo-100", "number": 3, "set": CHOICES}
        self.apply(entry)
        self.client.cookies.clear()
        self.login(self.admin)
        self.client.post("/api/questions/demo-100.3/verify/")
        version = catalog.get_exam("demo-100").version
        self.assertEqual(self.apply(entry), {"changed": 0, "unchanged": 0, "skipped": 1})
        self.assertEqual(
            (questions.get_question("demo-100", 3).status, catalog.get_exam("demo-100").version), ("Verified", version)
        )

    def test_a_stem_is_edited_by_replacement_once(self):
        question = questions.get_question("demo-100", 3)
        question.stem = "HOTSPOT\n\nWhat? ![Question Image](/api/media/microsoft/demo-100/images/q.png)"
        questions.save_question(question)
        entry = {
            "exam": "demo-100",
            "number": 3,
            "set": {"answer_text": "Use the portal."},
            "stem_replace": [["![Question Image](images/q.png)", ""]],
            "accept": ["reveal_only"],
        }
        self.apply(entry)
        question = questions.get_question("demo-100", 3)
        self.assertEqual(
            (question.stem, question.answer_text, question.type, question.accepted),
            ("HOTSPOT\n\nWhat?", "Use the portal.", "answer_reveal", "reveal_only"),
        )
        self.assertEqual(self.apply(entry)["changed"], 0)

    def test_an_area_is_set_by_name_and_an_unknown_name_is_an_error(self):
        self.assertEqual(self.apply({"exam": "demo-100", "number": 2, "area": "Compute"})["changed"], 1)
        self.assertEqual(questions.get_question("demo-100", 2).area_id, self.area_id("Compute"))
        self.assertEqual(questions.get_question("demo-100", 2).status, "Verified")
        with self.assertRaisesRegex(EditError, "no area named 'Nope'"):
            self.apply({"exam": "demo-100", "number": 2, "area": "Nope"})

    def test_accepting_a_problem_the_question_has_not_does_nothing(self):
        self.apply({"exam": "demo-100", "number": 1, "accept": ["reveal_only", "no_area"]})
        self.assertEqual(questions.get_question("demo-100", 1).accepted, "")
        self.apply({"exam": "demo-100", "number": 2, "accept": ["no_area"]})
        self.assertEqual(questions.get_question("demo-100", 2).accepted, "no_area")

    def test_invalid_edits_are_refused_before_anything_is_saved(self):
        bad = {**CHOICES, "payload": {"choices": [{"label": "A", "text": "One"}], "answers": ["Z"]}}
        with self.assertRaisesRegex(EditError, "invalid multiple_choice payload"):
            self.apply({"exam": "demo-100", "number": 3, "set": bad})
        with self.assertRaisesRegex(EditError, "cannot set"):
            self.apply({"exam": "demo-100", "number": 3, "set": {"status": "Verified"}})
        with self.assertRaisesRegex(EditError, "stem would be empty"):
            self.apply({"exam": "demo-100", "number": 3, "set": {"stem": " "}})
        self.assertEqual(questions.get_question("demo-100", 3).type, "answer_reveal")

    def test_missing_and_deleted_questions_are_skipped(self):
        self.client.cookies.clear()
        self.login(self.admin)
        self.client.delete("/api/questions/demo-100.2/")
        counts = self.apply(
            {"exam": "demo-100", "number": 2, "area": "Compute"},
            {"exam": "demo-100", "number": 99, "area": "Compute"},
            {"exam": "nope", "number": 1, "area": "Compute"},
        )
        self.assertEqual(counts, {"changed": 0, "unchanged": 0, "skipped": 3})

    def test_a_re_import_followed_by_the_edits_gives_the_same_result(self):
        entries = [
            {"exam": "demo-100", "number": 3, "set": CHOICES},
            {"exam": "demo-100", "number": 2, "area": "Compute"},
        ]
        self.apply(*entries)
        self.import_fixtures()
        self.assertEqual(
            (questions.get_question("demo-100", 3).type, questions.get_question("demo-100", 2).area_id),
            ("answer_reveal", self.area_id("Compute")),
        )
        self.apply(*entries)
        self.assertEqual(questions.get_question("demo-100", 3).type, "multiple_choice")

    def test_a_delete_entry_soft_deletes_once_and_survives_a_re_import(self):
        entry = {"exam": "demo-100", "number": 2, "delete": True}
        self.assertEqual(self.apply(entry)["changed"], 1)
        self.assertEqual(questions.get_question("demo-100", 2).deleted_by, "question-edits")
        self.assertEqual(self.apply(entry), {"changed": 0, "unchanged": 1, "skipped": 0})
        self.import_fixtures()
        self.assertTrue(questions.get_question("demo-100", 2).deleted_at)
        self.assertEqual(catalog.get_exam("demo-100").counts["questions"], 2)

    def test_a_question_verified_by_a_person_is_never_edited(self):
        question = questions.get_question("demo-100", 3)
        question.verified_by = "reviewer"
        questions.save_question(question)
        lines = []
        counts = apply_edits([{"exam": "demo-100", "number": 3, "set": CHOICES}], lines.append)
        self.assertEqual(counts, {"changed": 0, "unchanged": 0, "skipped": 1})
        self.assertEqual(
            (questions.get_question("demo-100", 3).type, lines),
            ("answer_reveal", ["skipped demo-100.3: verified by reviewer"]),
        )

    def test_the_command_reads_a_file(self):
        import json
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump([{"exam": "demo-100", "number": 2, "area": "Compute"}], handle)
        call_command("apply_question_edits", "--file", handle.name, stdout=__import__("io").StringIO())
        self.assertEqual(questions.get_question("demo-100", 2).area_id, self.area_id("Compute"))


class ShippedEditsTests(SimpleTestCase):
    def test_every_shipped_edit_is_well_formed_and_valid(self):
        entries = load_edits()
        seen = set()
        for entry in entries:
            key = (entry["exam"], entry["number"])
            self.assertNotIn(key, seen, key)
            seen.add(key)
            self.assertTrue(
                set(entry) <= {"exam", "number", "set", "area", "accept", "stem_replace", "delete", "note"}, key
            )
            self.assertTrue(entry.get("set") or entry.get("area") or entry.get("accept") or entry.get("delete"), key)
            if "type" in entry.get("set", {}):
                errors = Errors()
                VALIDATORS[entry["set"]["type"]](entry["set"]["payload"], errors)
                self.assertEqual(errors.messages, {}, key)
                self.assertTrue(entry["set"]["stem"].strip(), key)
            for old, new in entry.get("stem_replace", []):
                self.assertTrue(old, key)
        self.assertGreater(len(entries), 300)
