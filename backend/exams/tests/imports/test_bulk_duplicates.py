from django.test import override_settings

from exams.ai import embeddings
from exams.imports.matching import duplicates
from exams.store import panels as panel_store
from exams.store import questions
from exams.store.records import Panel
from exams.tests.support import StorageTestCase

BLOB = "Which Azure service stores unstructured data such as images and backups in the cloud"
SETS = "How many virtual machines can be placed inside one availability set at most"
KEYS = "Which feature rotates the encryption keys of a storage account automatically each year"
PAYLOAD = {
    "choices": [{"label": "A", "text": "Blob storage"}, {"label": "B", "text": "Queue storage"}],
    "answers": ["A"],
}


def draft(stem):
    return {"type": "multiple_choice", "stem": stem, "answer_text": "", "payload": PAYLOAD}


@override_settings(FOUNDRY_ENDPOINT="fake")
class ClosestTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("demo", areas=["One"])
        for number, stem in enumerate([BLOB, SETS, KEYS], 1):
            self.add_question("demo", number, type="multiple_choice", stem=stem, payload=PAYLOAD)
            embeddings.refresh_question(questions.get_question("demo", number))

    def test_the_closest_question_comes_first_with_its_score(self):
        (matches,) = duplicates.closest("demo", [draft(BLOB + " today")])
        self.assertEqual([match["number"] for match in matches][0], 1)
        self.assertEqual(len(matches), 3)
        self.assertEqual(matches, sorted(matches, key=lambda match: -match["score"]))
        self.assertGreater(matches[0]["score"], 0.8)

    def test_each_draft_gets_its_own_matches_and_short_stems_get_none(self):
        found = duplicates.closest("demo", [draft(SETS), draft("too short"), draft(KEYS)])
        self.assertEqual([found[0][0]["number"], found[1], found[2][0]["number"]], [2, [], 3])

    def test_case_study_text_in_front_of_the_question_does_not_hide_a_duplicate(self):
        background = "\n\n".join(
            [
                "Contoso is an online retail company that wants to modernize its analytics "
                "platform and uses many sources, teams and requirements."
            ]
            * 8
        )
        (plain,) = duplicates.closest("demo", [draft(BLOB)])
        first, second = BLOB[:45], BLOB[45:]
        (padded,) = duplicates.closest("demo", [draft(background + "\n\n" + first + "\n\n" + second)])
        self.assertEqual(padded[0]["number"], 1)
        self.assertGreater(padded[0]["score"], 0.85)
        self.assertGreater(plain[0]["score"], 0.99)

    def test_questions_that_share_a_pasted_case_study_do_not_match_each_other(self):
        case = "\n\n".join(f"Requirement {n}: the company keeps records of every region in a single vault." for n in range(12))
        stored = f"{case}\n\nYou need to meet the technical requirements for the vault.\n\nWhich object can you use to rotate keys"
        self.add_question("demo", 4, type="multiple_choice", stem=stored, payload=PAYLOAD)
        embeddings.refresh_question(questions.get_question("demo", 4))
        sibling = f"{case}\n\nYou need to plan the cluster integration of the application.\n\nWhat should you configure for scaling pods"
        (apart,) = duplicates.closest("demo", [draft(sibling)])
        (same,) = duplicates.closest("demo", [draft(stored)])
        self.assertLess(next((match["score"] for match in apart if match["number"] == 4), 0.0), 0.85)
        self.assertGreater(same[0]["score"], 0.93)

    def test_a_short_stem_has_no_tail(self):
        self.assertIsNone(duplicates.tail_of("a short stem"))
        self.assertIsNone(duplicates.tail_of("long text " * 100))  # one paragraph: nothing to cut
        stem = "\n\n".join(
            ["background paragraph with many words in it " * 6] * 3
            + ["You need to do the first thing.", "What should you do?"]
        )
        self.assertEqual(duplicates.tail_of(stem), "you need to do the first thing what should you do")
        self.assertEqual(
            duplicates.tail_of(stem + "\n\nNOTE: Each correct selection is worth one point."),
            "you need to do the first thing what should you do",
        )

    def test_the_same_answers_make_a_match_whatever_the_stem_says(self):
        options = [
            "Runtime logs",
            "Data insights",
            "Windows event log",
            "Azure Monitor metrics",
            "Activity log",
            "Diagnostic settings",
        ]
        payload = {
            "blanks": [
                {"id": "b1", "label": "To find the error details", "options": options, "answer": "Runtime logs"},
                {"id": "b2", "label": "To find the total number", "options": options, "answer": "Data insights"},
            ],
            "template": "",
            "templateMode": "",
        }
        self.add_question(
            "demo",
            4,
            type="dropdown",
            stem=(
                "You have an eventstream named EventStream1 and a transformation fails. You need to "
                "find the following error information."
            ),
            payload=payload,
        )
        (matches,) = duplicates.closest(
            "demo",
            [
                {
                    "type": "dropdown",
                    "stem": "The total number of errors - What should you use?",
                    "answer_text": "",
                    "payload": payload,
                }
            ],
        )
        self.assertEqual(matches[0]["number"], 4)
        self.assertGreaterEqual(matches[0]["score"], 0.99)

    def test_the_same_correct_answers_make_a_match_even_with_short_option_lists_and_another_type(self):
        blanks = {
            "blanks": [
                {
                    "id": "b1",
                    "label": "",
                    "options": ["queryinsights.frequently_run", "queryinsights.long_running"],
                    "answer": "queryinsights.frequently_run",
                },
                {
                    "id": "b2",
                    "label": "",
                    "options": ["number_of_failed_runs > 1", "number_of_runs > 1"],
                    "answer": "number_of_failed_runs > 1",
                },
            ],
            "template": "",
            "templateMode": "",
        }
        self.add_question(
            "demo",
            6,
            type="dropdown",
            stem="Complete the statement to troubleshoot the ad-hoc query problem.",
            payload=blanks,
        )
        slots = {
            "items": ["number_of_failed_runs > 1", "queryinsights.frequently_run", "other"],
            "slots": [
                {"id": "s1", "label": "FROM", "answer": "queryinsights.frequently_run", "index": 0},
                {"id": "s2", "label": "AND", "answer": "number_of_failed_runs > 1", "index": 1},
            ],
            "reuse": False,
            "template": "",
            "templateMode": "",
        }
        (matches,) = duplicates.closest(
            "demo",
            [
                {
                    "type": "drag_drop",
                    "stem": "A different wording that says nothing alike about anything",
                    "answer_text": "",
                    "payload": slots,
                }
            ],
        )
        self.assertEqual((matches[0]["number"], matches[0]["score"]), (6, 0.9))

    def test_correct_answers_that_say_too_little_do_not_make_a_match(self):
        self.assertIsNone(duplicates.correct_answers("dropdown", {"blanks": [{"answer": "Yes"}, {"answer": "No"}]}))
        self.assertIsNone(
            duplicates.correct_answers(
                "dropdown", {"blanks": [{"answer": "a long single answer with many words in it"}]}
            )
        )
        self.assertIsNone(
            duplicates.correct_answers(
                "multiple_choice", {"choices": [{"label": "A", "text": "x y z w"}], "answers": ["A"]}
            )
        )
        self.assertEqual(
            duplicates.correct_answers(
                "drag_drop", {"slots": [{"answer": "Run  ssh-keygen"}, {"answer": "Copy the key"}]}
            ),
            {"run ssh-keygen", "copy the key"},
        )

    def test_short_answer_lists_such_as_yes_and_no_do_not_make_a_match(self):
        payload = {
            "columns": ["Yes", "No"],
            "statements": [{"text": "A", "answer": "Yes"}, {"text": "B", "answer": "No"}],
        }
        self.add_question(
            "demo",
            5,
            type="statements",
            stem="A statement question about something quite different from the others here",
            payload=payload,
        )
        (matches,) = duplicates.closest(
            "demo",
            [
                {
                    "type": "statements",
                    "stem": "Another statement question that asks about quite another subject entirely",
                    "answer_text": "",
                    "payload": payload,
                }
            ],
        )
        self.assertLess(max((m["score"] for m in matches if m["number"] == 5), default=0.0), 0.8)

    def test_answer_words_ignore_the_stem_and_which_answer_is_correct(self):
        payload = {
            "choices": [
                {"label": "A", "text": "one long option text here"},
                {"label": "B", "text": "another long option text there"},
            ],
            "answers": ["A"],
        }
        flipped = {**payload, "answers": ["B"]}
        self.assertEqual(duplicates.answer_words(payload), duplicates.answer_words(flipped))

    def test_a_deleted_question_is_not_a_match(self):
        self.change_question("demo", 1, deleted_at="2026-01-01T00:00:00+00:00")
        (matches,) = duplicates.closest("demo", [draft(BLOB)])
        self.assertNotIn(1, [match["number"] for match in matches])

    def test_an_exam_without_vectors_has_no_matches(self):
        self.add_exam("empty")
        self.assertEqual(duplicates.closest("empty", [draft(BLOB)]), [[]])

    @override_settings(FOUNDRY_ENDPOINT="")
    def test_it_returns_none_when_duplicate_detection_is_off(self):
        self.assertIsNone(duplicates.closest("demo", [draft(BLOB)]))


SCENARIO_A = (
    "You have a KQL database that contains two tables named Stream and Reference. Both tables "
    "contain millions of rows. You need to reduce how long it takes to run the KQL queryset."
)
SCENARIO_B = (
    "You manage a Fabric pipeline that copies files from storage every night. The pipeline must "
    "retry failed copies and alert the team when a run fails twice in a row."
)
SOLUTION = (
    "Solution: You change the join type to kind outer so that the query returns more rows. Does this meet the goal?"
)
CHOICES = {"choices": [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}], "answers": ["B"]}


@override_settings(FOUNDRY_ENDPOINT="fake")
class PanelAwareTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("demo", areas=["One"])
        for panel_id, text in (("A", SCENARIO_A), ("B", SCENARIO_B)):
            panel_store.save_panel(
                Panel(exam="demo", id=panel_id, kind="scenario", ref=panel_id, title=panel_id, markdown=text)
            )
        self.add_question(
            "demo", 10, type="multiple_choice", stem=SOLUTION, payload=CHOICES, panel_id="A", panel_kind="scenario"
        )
        self.add_question(
            "demo", 11, type="multiple_choice", stem=SOLUTION, payload=CHOICES, panel_id="B", panel_kind="scenario"
        )
        self.add_question(
            "demo",
            12,
            type="multiple_choice",
            stem=SCENARIO_B + "\n\nSolution: You add a timer trigger every hour instead. Does this meet the goal?",
            payload=CHOICES,
        )
        for number in (10, 11, 12):
            embeddings.refresh_question(questions.get_question("demo", number))

    def draft(self, stem, scenario=None):
        return {
            "type": "multiple_choice",
            "stem": stem,
            "answer_text": "",
            "payload": CHOICES,
            **({"new_panel": {"kind": "scenario", "title": "t", "markdown": scenario}} if scenario else {}),
        }

    def test_a_question_in_a_scenario_the_exam_has_is_compared_with_that_scenarios_questions_only(self):
        (matches,) = duplicates.closest("demo", [self.draft(SOLUTION, SCENARIO_A + " It also has a code listing.")])
        self.assertEqual(matches[0]["number"], 10)
        self.assertGreater(matches[0]["score"], 0.95)
        self.assertNotIn(11, [match["number"] for match in matches])
        (other,) = duplicates.closest("demo", [self.draft(SOLUTION, SCENARIO_B)])
        self.assertEqual(other[0]["number"], 11)
        self.assertNotIn(10, [match["number"] for match in other])

    def test_a_question_in_a_scenario_the_exam_does_not_have_does_not_match_the_same_words_of_another_scenario(self):
        unknown = (
            "You maintain a Power BI report with a scheduled refresh that regularly takes far too "
            "long during the working day."
        )
        (matches,) = duplicates.closest("demo", [self.draft(SOLUTION, unknown)])
        self.assertLess(max((match["score"] for match in matches), default=0.0), 0.8)

    def test_it_matches_a_bank_question_that_keeps_the_scenario_in_its_stem(self):
        stem = "Solution: You add a timer trigger every hour instead. Does this meet the goal?"
        unknown = SCENARIO_B + " The team also wants a weekly summary."
        (matches,) = duplicates.closest("demo", [self.draft(stem, unknown)])
        self.assertEqual(matches[0]["number"], 12)

    def test_a_question_without_a_scenario_is_compared_with_everything_as_before(self):
        (matches,) = duplicates.closest("demo", [self.draft(SOLUTION)])
        self.assertEqual({match["number"] for match in matches[:2]}, {10, 11})


@override_settings(FOUNDRY_ENDPOINT="fake")
class WithinFileTests(StorageTestCase):
    def test_a_repeated_question_points_at_the_earlier_copy(self):
        found = duplicates.within_file([draft(BLOB), draft(SETS), draft(BLOB + " today"), draft(KEYS)])
        self.assertEqual(list(found), [2])
        self.assertEqual(found[2][0], 0)
        self.assertGreater(found[2][1], 0.93)

    def test_questions_of_one_case_study_are_not_twins_but_a_real_repeat_is(self):
        case = "\n\n".join(f"Requirement {n}: the company keeps records of every region in a single vault." for n in range(12))
        first = draft(f"{case}\n\nYou need to meet the technical requirements for the vault.\n\nWhich object can you use to rotate keys")
        sibling = draft(f"{case}\n\nYou need to plan the cluster integration of the application.\n\nWhat should you configure for scaling pods")
        repeat = draft(first["stem"])
        self.assertEqual(duplicates.within_file([first, sibling]), {})
        self.assertEqual(list(duplicates.within_file([first, sibling, repeat])), [2])

    def test_unrelated_questions_and_skipped_drafts_have_no_twin(self):
        self.assertEqual(duplicates.within_file([draft(BLOB), None, draft(SETS), draft("too short")]), {})
        self.assertEqual(duplicates.within_file([draft(BLOB)]), {})

    def test_it_is_off_without_the_embedding_service(self):
        with override_settings(FOUNDRY_ENDPOINT=""):
            self.assertEqual(duplicates.within_file([draft(BLOB), draft(BLOB)]), {})

    def test_large_files_are_compared_in_blocks_with_the_same_result(self):
        from unittest import mock

        drafts = [draft(BLOB), draft(SETS), draft(KEYS), draft(BLOB + " now"), draft(SETS + " now")]
        whole = duplicates.within_file(drafts)
        with mock.patch.object(duplicates, "ROWS", 2):
            blocks = duplicates.within_file(drafts)
        self.assertEqual({position: twin[0] for position, twin in blocks.items()}, {3: 0, 4: 1})
        self.assertEqual(blocks, whole)
