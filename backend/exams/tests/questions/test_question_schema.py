from django.test import SimpleTestCase

from exams.questions.question_validation import VALIDATORS, Errors
from exams.questions.schema import check_question, from_internal, to_internal, v2_path
from exams.questions.schema.canonical import canonical
from exams.questions.schema.strict import compact, to_strict


def internal_of(question):
    converted = to_internal(question)
    return (
        converted["type"],
        converted["stem"],
        converted["explanation"],
        converted["answer_text"],
        converted["payload"],
    )


def problems(question):
    converted = to_internal(question)
    errors = Errors()
    VALIDATORS[converted["type"]](converted["payload"], errors)
    return errors.messages


CHOICE = {
    "type": "choice",
    "text": "Which item copies data?",
    "choices": [{"text": "a dataflow"}, {"text": "a data pipeline", "correct": True}, {"text": "a notebook"}],
}
DROPDOWN_ROWS = {
    "type": "dropdown",
    "text": "Select the value for each setting.",
    "blanks": [
        {"label": "Networks", "options": ["1", "2", "3"], "correct": "1"},
        {"label": "Subnets", "options": ["1", "2", "3"], "correct": "3"},
    ],
}
DROPDOWN_CODE = {
    "type": "dropdown",
    "layout": "code",
    "text": "Complete the query.",
    "template": "T\n| {{a}} X\n| {{b}} Y",
    "blanks": [
        {"id": "a", "options": ["extend", "project"], "correct": "extend"},
        {"id": "b", "options": ["extend", "project"], "correct": "project"},
    ],
}
MATCHING = {
    "type": "matching",
    "text": "Match the tools.",
    "reuse": True,
    "items": ["Penetration testing", "Static code analysis", "Threat modeling"],
    "targets": [
        {"label": "Pull request", "correct": "Static code analysis"},
        {"label": "Delivery", "correct": "Penetration testing"},
    ],
}
ORDERING = {
    "type": "ordering",
    "text": "Which three actions in sequence?",
    "steps": ["Generate a key", "Add the public key", "Clone the repository"],
    "distractors": ["Create a vault", "Add the private key"],
}
STATEMENTS = {
    "type": "statements",
    "text": "Yes or No?",
    "statements": [
        {"text": "Six accounts are created.", "correct": "Yes"},
        {"text": "They are created in parallel.", "correct": "No"},
    ],
}
REVEAL = {"type": "reveal", "text": "Which icon?", "answer": "The Cloud Shell icon, right of the search box."}
ALL = [CHOICE, DROPDOWN_ROWS, DROPDOWN_CODE, MATCHING, ORDERING, STATEMENTS, REVEAL]


class ConversionTests(SimpleTestCase):
    def test_every_type_is_a_well_formed_valid_question_that_survives_a_round_trip(self):
        for question in ALL:
            with self.subTest(question["type"]):
                self.assertEqual(check_question(question), {})
                self.assertEqual(problems(question), {})
                back = from_internal(*internal_of(question))
                self.assertEqual(back["type"], question["type"])
                self.assertEqual(canonical(*internal_of(back)), canonical(*internal_of(question)))

    def test_choices_get_letters_and_the_flag_becomes_the_answer(self):
        payload = to_internal(CHOICE)["payload"]
        self.assertEqual(
            payload["choices"],
            [
                {"label": "A", "text": "a dataflow"},
                {"label": "B", "text": "a data pipeline"},
                {"label": "C", "text": "a notebook"},
            ],
        )
        self.assertEqual(payload["answers"], ["B"])

    def test_a_dropdown_without_template_uses_rows_and_gets_ids(self):
        payload = to_internal(DROPDOWN_ROWS)["payload"]
        self.assertEqual(
            (payload["template"], payload["templateMode"], [blank["id"] for blank in payload["blanks"]]),
            ("", "", ["blank1", "blank2"]),
        )

    def test_a_template_without_layout_is_prose_and_a_layout_without_template_is_rows(self):
        prose = to_internal({**DROPDOWN_CODE, "layout": None})["payload"]
        self.assertEqual(prose["templateMode"], "prose")
        rows = to_internal({**DROPDOWN_CODE, "layout": "rows"})["payload"]
        self.assertEqual((rows["template"], rows["templateMode"]), ("", ""))

    def test_matching_keeps_reuse_distractors_and_target_labels(self):
        payload = to_internal(MATCHING)["payload"]
        self.assertTrue(payload["reuse"])
        self.assertEqual(payload["items"], MATCHING["items"])
        self.assertEqual(
            [(slot["label"], slot["answer"]) for slot in payload["slots"]],
            [("Pull request", "Static code analysis"), ("Delivery", "Penetration testing")],
        )

    def test_an_ordering_becomes_step_targets_and_its_pool_is_shuffled_but_stable(self):
        first, second = to_internal(ORDERING)["payload"], to_internal(ORDERING)["payload"]
        self.assertEqual(
            [(slot["label"], slot["answer"]) for slot in first["slots"]],
            [("Step 1", "Generate a key"), ("Step 2", "Add the public key"), ("Step 3", "Clone the repository")],
        )
        self.assertEqual(sorted(first["items"]), sorted(ORDERING["steps"] + ORDERING["distractors"]))
        self.assertNotEqual(first["items"][:3], ORDERING["steps"])
        self.assertEqual(first["items"], second["items"])
        self.assertFalse(first["reuse"])

    def test_an_ordering_without_distractors_is_still_not_in_the_answer_order(self):
        items = to_internal({**ORDERING, "distractors": []})["payload"]["items"]
        self.assertNotEqual(items, ORDERING["steps"])

    def test_statements_default_to_yes_and_no_and_keep_their_own_columns(self):
        self.assertEqual(to_internal(STATEMENTS)["payload"]["columns"], ["Yes", "No"])
        own = to_internal(
            {
                **STATEMENTS,
                "columns": ["Configured", "Not configured"],
                "statements": [{"text": "Retry", "correct": "Configured"}],
            }
        )
        self.assertEqual(own["payload"]["columns"], ["Configured", "Not configured"])
        self.assertNotIn(
            "columns",
            from_internal(
                "statements", "t", "", "", {"columns": ["Yes", "No"], "statements": [{"text": "a", "answer": "Yes"}]}
            ),
        )

    def test_a_reveal_keeps_its_answer_text(self):
        converted = to_internal(REVEAL)
        self.assertEqual(
            (converted["type"], converted["answer_text"], converted["payload"]), ("answer_reveal", REVEAL["answer"], {})
        )

    def test_an_internal_drag_drop_with_step_targets_reads_as_an_ordering_and_others_as_matching(self):
        steps = {
            "items": ["b", "a", "x"],
            "slots": [
                {"id": "1", "label": "Step 1:", "answer": "a", "index": 0},
                {"id": "2", "label": "Step 2:", "answer": "b", "index": 1},
            ],
            "reuse": False,
            "template": "",
            "templateMode": "",
        }
        self.assertEqual(
            from_internal("drag_drop", "t", "", "", steps),
            {"type": "ordering", "text": "t", "steps": ["a", "b"], "distractors": ["x"]},
        )
        self.assertEqual(from_internal("drag_drop", "t", "", "", {**steps, "reuse": True})["type"], "matching")
        self.assertEqual(
            from_internal(
                "drag_drop",
                "t",
                "",
                "",
                {**steps, "slots": [{**steps["slots"][0], "label": "Pull request"}, steps["slots"][1]]},
            )["type"],
            "matching",
        )

    def test_a_changed_answer_changes_the_canonical_form(self):
        changed = {
            **CHOICE,
            "choices": [{"text": "a dataflow", "correct": True}, {"text": "a data pipeline"}, {"text": "a notebook"}],
        }
        self.assertNotEqual(canonical(*internal_of(CHOICE)), canonical(*internal_of(changed)))


class ShapeTests(SimpleTestCase):
    def test_unknown_fields_and_types_are_named(self):
        errors = check_question({**CHOICE, "choises": []}, "questions[2]")
        self.assertIn("Unknown field", errors["questions[2].choises"])
        self.assertIn(
            "Choose one of", check_question({"type": "pick", "text": "x"}, "questions[0]")["questions[0].type"]
        )
        self.assertIn("Must be an object", check_question("text", "questions[1]")["questions[1]"])

    def test_required_fields_and_types_are_checked_with_paths(self):
        self.assertEqual(check_question({"type": "choice"})["text"], "This field is required.")
        self.assertEqual(check_question({"type": "choice", "text": "x"})["choices"], "This field is required.")
        errors = check_question(
            {"type": "dropdown", "text": "x", "blanks": [{"options": "1,2", "correct": 3}], "layout": "grid"}
        )
        self.assertEqual(sorted(errors), ["blanks[0].correct", "blanks[0].options", "layout"])
        self.assertIn(
            "Unknown field",
            check_question({"type": "choice", "text": "x", "choices": [{"text": "a", "right": True}]})[
                "choices[0].right"
            ],
        )

    def test_an_ordering_needs_two_steps(self):
        self.assertEqual(
            check_question({**ORDERING, "steps": ["only one"]}), {"steps": "An ordering needs at least 2 steps."}
        )

    def test_the_status_cannot_be_set_from_a_file(self):
        self.assertIn("status", check_question({**CHOICE, "status": "Verified"}))


class PathTests(SimpleTestCase):
    def test_internal_paths_become_the_paths_of_the_file(self):
        cases = [
            ("dropdown", "payload.blanks.2.answer", "blanks[2].correct"),
            ("dropdown", "payload.blanks.0.options", "blanks[0].options"),
            ("dropdown", "payload.templateMode", "layout"),
            ("dropdown", "payload.template", "template"),
            ("choice", "payload.answers", "choices"),
            ("choice", "payload.choices.1.text", "choices[1].text"),
            ("matching", "payload.slots.0.answer", "targets[0].correct"),
            ("ordering", "payload.slots", "steps"),
            ("ordering", "payload.items", "steps"),
            ("statements", "payload.statements.3.answer", "statements[3].correct"),
            ("reveal", "answer_text", "answer"),
            ("choice", "stem", "text"),
            ("choice", "area_id", "area"),
        ]
        for kind, internal, expected in cases:
            with self.subTest(internal):
                self.assertEqual(v2_path(kind, internal), expected)
        self.assertEqual(
            v2_path("dropdown", "payload.blanks.1.answer", "questions[7]"), "questions[7].blanks[1].correct"
        )


class StrictFormTests(SimpleTestCase):
    def test_the_strict_form_has_every_field_of_its_type_and_the_compact_form_gets_back_what_was_written(self):
        for question in ALL:
            with self.subTest(question["type"]):
                strict = to_strict(question)
                self.assertEqual(compact(strict), compact(to_strict(compact(strict))))
                self.assertEqual(check_question(compact(strict)), {})
                self.assertEqual(canonical(*internal_of(compact(strict))), canonical(*internal_of(question)))

    def test_fields_that_hold_nothing_are_left_out_of_the_compact_form(self):
        strict = to_strict(
            {"type": "dropdown", "text": "x", "blanks": [{"label": "L", "options": ["a", "b"], "correct": "a"}]}
        )
        self.assertEqual(strict["layout"], "rows")
        self.assertEqual(strict["blanks"][0]["id"], "")
        self.assertEqual(
            compact(strict),
            {"type": "dropdown", "text": "x", "blanks": [{"label": "L", "options": ["a", "b"], "correct": "a"}]},
        )
        choice = compact(
            to_strict({"type": "choice", "text": "x", "choices": [{"text": "a", "correct": True}, {"text": "b"}]})
        )
        self.assertEqual(choice["choices"], [{"text": "a", "correct": True}, {"text": "b"}])

    def test_a_template_keeps_its_layout_and_ids(self):
        compacted = compact(to_strict(DROPDOWN_CODE))
        self.assertEqual((compacted["layout"], compacted["blanks"][0]["id"]), ("code", "a"))
