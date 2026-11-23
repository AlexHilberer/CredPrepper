import json
import random
import unittest
from unittest import mock

from django.test import SimpleTestCase

from exams.assistants.mcp_data import grade, present, service
from exams.core import text as clean
from exams.store import catalog
from exams.store import progress as progress_store
from exams.store.records import Panel, Question
from exams.tests.support import StorageTestCase

CHOICES = [
    {"label": "A", "text": "Blob storage"},
    {"label": "B", "text": "**Queue** storage"},
    {"label": "C", "text": "Table storage"},
]
PAYLOADS = {
    "multiple_choice": {"choices": CHOICES, "answers": ["A", "C"]},
    "single": {"choices": CHOICES, "answers": ["B"]},
    "dropdown": {
        "blanks": [
            {"id": "b1", "label": "Tier", "options": ["Hot", "Cool"], "answer": "Cool"},
            {"id": "b2", "label": "Redundancy", "options": ["LRS", "GRS"], "answer": "GRS"},
        ]
    },
    "drag_drop": {
        "items": ["Alpha", "Beta", "Gamma"],
        "slots": [{"id": "s1", "label": "First", "answer": "Beta"}, {"id": "s2", "label": "Second", "answer": "Alpha"}],
        "reuse": False,
    },
    "statements": {
        "columns": ["Yes", "No"],
        "statements": [{"text": "It is cheap.", "answer": "Yes"}, {"text": "It is fast.", "answer": "No"}],
    },
}


class CleanTests(SimpleTestCase):
    def test_markdown_html_and_tables_become_readable_text(self):
        text, pictures = clean.plain_text(
            "## Task\n\nUse **Azure** `CLI`. See [docs](https://x.y).\n\n| Name | Size "
            "|\n|---|---|\n| VM1 | 4 |\n\n<p>Line<br>two &amp; more</p>\n\n```sql\nSELECT "
            "1\n```\n![Exhibit](/api/media/a/b/images/x.png)"
        )
        self.assertEqual(pictures, [{"alt": "Exhibit", "link": "/api/media/a/b/images/x.png"}])
        for kept in (
            "Task",
            "Use Azure CLI. See docs.",
            "Name, Size.",
            "VM1, 4.",
            "Line",
            "two & more",
            "SELECT 1",
            "(picture 1)",
        ):
            self.assertIn(kept, text)
        for gone in ("**", "`", "|", "<p>", "---", "```", "!["):
            self.assertNotIn(gone, text)

    def test_empty_input_and_lists(self):
        self.assertEqual(clean.plain_text(None), ("", []))
        self.assertEqual(clean.plain_text("- one\n- two")[0], "one\ntwo")


class GradeTests(StorageTestCase):
    def question(self, kind):
        payload = PAYLOADS[kind]
        return Question(
            exam="x", number=1, type="multiple_choice" if kind in ("single",) else kind, payload=payload, stem="s"
        )

    def test_multiple_choice_needs_exactly_the_right_set_in_any_form(self):
        question = self.question("multiple_choice")
        for right in (
            ["A", "C"],
            ["c", "a"],
            "A, C",
            "A and C",
            {"choices": ["A", "C"]},
            ["Blob storage", "Table storage"],
        ):
            self.assertEqual(grade.grade(question, right)["correct"], 1, right)
        for wrong in (["A"], ["A", "B", "C"], ["B"], [], "", None, ["Z"]):
            self.assertEqual(grade.grade(question, wrong)["correct"], 0, wrong)
        self.assertEqual([c["letter"] for c in grade.grade(question, ["B"])["correct_choices"]], ["A", "C"])

    def test_dropdown_counts_every_blank_by_id_label_number_or_order(self):
        question = self.question("dropdown")
        for answer in (
            {"b1": "Cool", "b2": "GRS"},
            {"Tier": "cool", "redundancy": "grs"},
            {"1": "Cool", "2": "GRS"},
            ["Cool", "GRS"],
            {"blanks": {"b1": "Cool", "b2": "GRS"}},
        ):
            self.assertEqual(
                (grade.grade(question, answer)["correct"], grade.grade(question, answer)["total"]), (2, 2), answer
            )
        half = grade.grade(question, {"b1": "Cool", "b2": "LRS"})
        self.assertEqual(
            (half["correct"], half["total"], [part["ok"] for part in half["parts"]]), (1, 2, [True, False])
        )
        self.assertEqual(half["parts"][1]["expected"], "GRS")
        self.assertEqual(grade.grade(question, None)["correct"], 0)

    def test_drag_drop_and_statements(self):
        drag = self.question("drag_drop")
        self.assertEqual(grade.grade(drag, {"First": "Beta", "Second": "Alpha"})["correct"], 2)
        self.assertEqual(grade.grade(drag, ["Beta", "Gamma"])["correct"], 1)
        statements = self.question("statements")
        self.assertEqual(grade.grade(statements, ["yes", "No"])["correct"], 2)
        self.assertEqual(grade.grade(statements, {"1": "Yes", "2": "Yes"})["correct"], 1)

    def test_a_reveal_only_question_cannot_be_graded(self):
        with self.assertRaises(ValueError):
            grade.grade(Question(exam="x", number=1, type="answer_reveal"), "x")


class PresentTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.exam = self.add_exam("az-1", areas=["Storage"])

    def shown(self, kind, **fields):
        question = Question(
            exam="az-1",
            number=1,
            type="multiple_choice" if kind == "single" else kind,
            payload=PAYLOADS[kind],
            stem="Which **service**?\n\n![x](/api/media/a.png)",
            explanation="Because docs.",
            area_id=1,
            **fields,
        )
        return present.present(question, self.exam, None, "token")

    def test_no_answer_and_no_explanation_ever_reaches_the_assistant(self):
        for kind in PAYLOADS:
            text = json.dumps(self.shown(kind))
            for secret in ("Because docs", '"answers"', '"correct"', '"answer"'):
                self.assertNotIn(secret, text, (kind, secret))

    def test_each_type_comes_with_what_is_needed_to_answer_it(self):
        multiple = self.shown("multiple_choice")
        self.assertEqual(
            (multiple["selection"], multiple["choices"][1]), ("multiple", {"letter": "B", "text": "Queue storage"})
        )
        self.assertEqual(self.shown("single")["selection"], "single")
        self.assertEqual(
            [blank["options"] for blank in self.shown("dropdown")["blanks"]], [["Hot", "Cool"], ["LRS", "GRS"]]
        )
        drag = self.shown("drag_drop")
        self.assertEqual(
            (drag["items"], [t["label"] for t in drag["targets"]]), (["Alpha", "Beta", "Gamma"], ["First", "Second"])
        )
        self.assertEqual([s["text"] for s in self.shown("statements")["statements"]], ["It is cheap.", "It is fast."])
        shown = self.shown("single")
        self.assertEqual(
            (shown["prompt"], shown["pictures"], shown["area"]),
            (
                "Which service?\n\n (picture 1)".replace("\n\n (", "\n\n(").strip(),
                [{"alt": "x", "link": "/api/media/a.png"}],
                "Storage",
            ),
        )

    def test_a_case_study_comes_as_context_and_long_text_is_cut(self):
        panel = Panel(exam="az-1", id="p", kind="case_study", ref="r", title="Contoso", markdown="word " * 2000)
        question = Question(exam="az-1", number=1, type="multiple_choice", payload=PAYLOADS["single"], stem="s")
        context = present.present(question, self.exam, panel, "t")["context"]
        self.assertEqual((context["title"], context["kind"]), ("Contoso", "case_study"))
        self.assertTrue(context["text"].endswith("…") and len(context["text"]) < 4100)


class ServiceTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.exam = self.add_exam("az-1", code="AZ-1", areas=["Storage", "Compute"])
        for number, (kind, area) in enumerate(
            [("single", 1), ("multiple_choice", 1), ("dropdown", 2), ("statements", 2), ("drag_drop", 2)], 1
        ):
            self.add_question(
                "az-1",
                number,
                type="multiple_choice" if kind == "single" else kind,
                payload=PAYLOADS[kind],
                stem=f"Question {number}",
                area_id=area,
                status="Verified",
            )
        self.add_question("az-1", 6, type="answer_reveal", stem="Picture only", area_id=1, status="Verified")
        self.add_question(
            "az-1",
            7,
            type="multiple_choice",
            payload=PAYLOADS["single"],
            stem="Unverified",
            area_id=1,
            status="Unverified",
        )
        self.add_question(
            "az-1",
            8,
            type="multiple_choice",
            payload=PAYLOADS["single"],
            stem="Retired",
            area_id=1,
            status="Verified",
            retired=True,
        )
        self.user, self.other = self.make_user("ann"), self.make_user("bob")
        self.numbers = lambda: sorted(row["number"] for row in service.practisable(self.exam))

    def test_only_verified_live_questions_that_are_not_reveal_only_are_practised(self):
        self.assertEqual(self.numbers(), [1, 2, 3, 4, 5])

    def test_next_question_is_random_never_repeats_what_was_answered_and_runs_out(self):
        seen = set()
        for _ in range(5):
            shown = service.next_question(self.user, "az-1", rng=random.Random(len(seen)))
            self.assertFalse(shown["finished"])
            self.assertNotIn(shown["number"], seen)
            seen.add(shown["number"])
            service.check_answer(self.user, shown["question_token"], None)
        self.assertEqual(seen, {1, 2, 3, 4, 5})
        done = service.next_question(self.user, "AZ-1")
        self.assertTrue(done["finished"])
        self.assertIn("mistakes", done["message"])

    def test_the_order_is_random(self):
        firsts = {service.next_question(self.user, "az-1", rng=random.Random(seed))["number"] for seed in range(30)}
        self.assertGreater(len(firsts), 2)

    def test_focus_and_areas_narrow_the_choice(self):
        shown = service.next_question(self.user, "az-1", areas=["compute"])
        self.assertIn(shown["number"], {3, 4, 5})
        right = service.next_question(self.user, "az-1", areas=["Storage"], rng=random.Random(1))
        service.check_answer(self.user, right["question_token"], ["B"] if right["number"] == 1 else ["A", "C"])
        self.assertTrue(service.next_question(self.user, "az-1", areas=["Storage"], focus="mistakes")["finished"])
        service.check_answer(
            self.user,
            service.next_question(self.user, "az-1", areas=["Compute"], rng=random.Random(2))["question_token"],
            None,
        )
        self.assertEqual(
            service.next_question(self.user, "az-1", areas=["Compute"], focus="mistakes")["finished"], False
        )
        with self.assertRaisesRegex(service.AssistantError, "Unknown area"):
            service.next_question(self.user, "az-1", areas=["Nope"])
        with self.assertRaises(service.AssistantError):
            service.next_question(self.user, "az-1", focus="sometimes")

    def test_checking_saves_progress_like_the_web_app_and_respects_the_switch(self):
        shown = service.next_question(self.user, "az-1", areas=["Storage"], rng=random.Random(3))
        result = service.check_answer(self.user, shown["question_token"], ["B"] if shown["number"] == 1 else ["A"])
        self.assertTrue(result["progress_saved"])
        saved = progress_store.get_progress(self.user.id, "az-1")
        self.assertEqual(
            (saved.results[str(shown["number"])], saved.last_number),
            ([result["correct"], result["total"]], shown["number"]),
        )
        self.user.preferences = {"track_practice": False}
        again = service.next_question(self.user, "az-1", areas=["Storage"], focus="any", rng=random.Random(4))
        self.assertFalse(service.check_answer(self.user, again["question_token"], ["B"])["progress_saved"])
        self.assertEqual(len(progress_store.get_progress(self.user.id, "az-1").results), 1)

    def test_the_result_names_the_correct_answers_and_the_explanation(self):
        self.change_question("az-1", 1, explanation="See **the docs**.")
        token = service.sign(self.user, "az-1", 1)
        result = service.check_answer(self.user, token, ["A"])
        self.assertEqual(
            (result["all_correct"], result["explanation"], result["correct_choices"][0]["letter"]),
            (False, "See the docs.", "B"),
        )

    def test_a_token_belongs_to_one_person_and_expires(self):
        token = service.sign(self.user, "az-1", 1)
        for stranger in (self.other,):
            with self.assertRaisesRegex(service.AssistantError, "expired or is not valid"):
                service.check_answer(stranger, token, ["A"])
        with self.assertRaises(service.AssistantError):
            service.check_answer(self.user, token + "x", ["A"])
        with mock.patch.object(service, "TOKEN_MAX_AGE", -1), self.assertRaises(service.AssistantError):
            service.check_answer(self.user, token, ["A"])

    def test_a_question_retired_after_it_was_served_is_no_longer_gradable(self):
        token = service.sign(self.user, "az-1", 1)
        self.change_question("az-1", 1, retired=True)
        with self.assertRaisesRegex(service.AssistantError, "no longer available"):
            service.check_answer(self.user, token, ["B"])

    def test_the_exam_list_and_overview_show_progress_and_find_exams_by_code_or_words(self):
        service.check_answer(self.user, service.sign(self.user, "az-1", 1), ["B"])
        listed = service.list_exams(self.user, "az-1")
        self.assertEqual([(e["exam"], e["answered_by_you"]) for e in listed["exams"]], [("AZ-1", 1)])
        self.assertEqual(service.list_exams(self.user, "nothing like this")["exams"], [])
        summary = service.overview(self.user, "az-1")
        self.assertEqual(
            (summary["questions"], summary["answered"], summary["all_correct"], summary["last_question"]), (5, 1, 1, 1)
        )
        self.assertEqual({(a["area"], a["questions"]) for a in summary["areas"]}, {("Storage", 2), ("Compute", 3)})
        with self.assertRaises(service.AssistantError):
            service.overview(self.user, "unknown")

    def test_retired_exams_do_not_exist_for_an_assistant(self):
        exam = catalog.get_exam("az-1")
        exam.is_retired = True
        catalog.save_exam(exam)
        with self.assertRaises(service.AssistantError):
            service.find_exam("AZ-1")
        self.assertEqual(service.list_exams(self.user)["exams"], [])


class SpokenAnswerTests(unittest.TestCase):
    CHOICES = [{"label": "A", "text": "Azure AD"}, {"label": "B", "text": "Hot tier"}, {"label": "C", "text": "Queue"}]

    def test_a_short_choice_text_is_one_answer_and_compact_letters_are_several(self):
        from exams.assistants.mcp_data.grade import letters_given

        self.assertEqual(letters_given("Azure AD", self.CHOICES), {"A"})
        self.assertEqual(letters_given("hot tier", self.CHOICES), {"B"})
        self.assertEqual(letters_given("AC", self.CHOICES), {"A", "C"})
        self.assertEqual(letters_given("a and c", self.CHOICES), {"A", "C"})
