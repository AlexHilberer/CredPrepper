from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from exams.practice import study
from exams.store.records import Study


def fresh():
    return Study(user="u", exam="demo")


class OutcomeAndBoxTests(SimpleTestCase):
    def test_outcome_is_good_partial_or_wrong(self):
        self.assertEqual([study.outcome_of(1, 1), study.outcome_of(2, 3), study.outcome_of(0, 2)], [0, 1, 2])

    def test_right_moves_up_wrong_goes_to_one_and_a_new_question_starts_in_box_one(self):
        self.assertEqual([study.box_after(box, study.GOOD) for box in range(6)], [2, 2, 3, 4, 5, 5])
        self.assertEqual([study.box_after(box, study.WRONG) for box in range(6)], [1] * 6)
        self.assertEqual([study.box_after(box, study.PARTIAL) for box in range(6)], [1, 1, 2, 3, 4, 5])

    def test_results_are_counted_per_mode_and_move_the_shared_box(self):
        saved = fresh()
        study.record(saved, "practice", 1, study.GOOD)
        study.record(saved, "cards", 1, study.GOOD)
        study.record(saved, "exam", 1, study.WRONG)
        entry = saved.questions["1"]
        self.assertEqual(
            (entry["practice"], entry["cards"], entry["exam"], entry["box"]), ([1, 0, 0], [1, 0, 0], [0, 0, 1], 1)
        )

    def test_a_correction_replaces_the_last_result(self):
        saved = fresh()
        study.record(saved, "cards", 1, study.GOOD)
        study.record(saved, "cards", 1, study.GOOD)
        study.record(saved, "cards", 1, study.WRONG, replace_last=True)
        entry = saved.questions["1"]
        self.assertEqual((entry["cards"], entry["box"]), ([1, 0, 1], 1))

    def test_memory_groups(self):
        saved = fresh()
        for box, number in [(0, 1), (2, 2), (3, 3), (5, 4)]:
            saved.questions[str(number)] = {"box": box}
        rows = [{"number": number} for number in range(1, 6)]
        pick = lambda *names: [row["number"] for row in study.narrow(rows, saved, memory=names)]
        self.assertEqual(
            (pick("new"), pick("poor"), pick("medium"), pick("good"), pick("poor", "good")),
            ([1, 5], [2], [3], [4], [2, 4]),
        )


class DeleteResultsTests(SimpleTestCase):
    def setUp(self):
        self.saved = fresh()
        study.record(self.saved, "practice", 1, study.GOOD)
        study.record(self.saved, "cards", 1, study.WRONG)
        study.record(self.saved, "cards", 2, study.GOOD)

    def test_one_question_with_every_mode_loses_its_box_too(self):
        study.delete_results(self.saved, 1)
        self.assertEqual(list(self.saved.questions), ["2"])

    def test_one_mode_keeps_the_others(self):
        study.delete_results(self.saved, mode="cards")
        self.assertEqual(list(self.saved.questions), ["1"])
        self.assertNotIn("cards", self.saved.questions["1"])
        self.assertEqual(self.saved.questions["1"]["practice"], [1, 0, 0])

    def test_all_questions_all_modes(self):
        study.delete_results(self.saved)
        self.assertEqual(self.saved.questions, {})


class TagTests(SimpleTestCase):
    def test_tags_are_set_replaced_and_merged_case_insensitively(self):
        saved = fresh()
        study.set_tags(saved, 1, ["Networking", " vnet  basics "])
        study.set_tags(saved, 2, ["networking"], marked=True)
        self.assertEqual(saved.tags, {"Networking": [1, 2], "vnet basics": [1]})
        self.assertEqual(saved.marked, [2])
        study.set_tags(saved, 1, [], marked=False)
        self.assertEqual(saved.tags, {"Networking": [2]})

    def test_the_mark_is_left_alone_when_not_sent(self):
        saved = fresh()
        study.set_tags(saved, 1, [], marked=True)
        study.set_tags(saved, 1, ["a"])
        self.assertEqual(saved.marked, [1])

    def test_limits_and_bad_names_are_refused(self):
        saved = fresh()
        with self.assertRaises(ValidationError):
            study.set_tags(saved, 1, [" "])
        with self.assertRaises(ValidationError):
            study.set_tags(saved, 1, ["x" * (study.MAX_TAG_LENGTH + 1)])
        with self.assertRaises(ValidationError):
            study.set_tags(saved, 1, [f"t{index}" for index in range(study.MAX_TAGS_PER_QUESTION + 1)])
        for index in range(study.MAX_TAGS_PER_EXAM):
            study.set_tags(saved, index + 1, [f"tag{index}"])
        with self.assertRaises(ValidationError):
            study.set_tags(saved, 999, ["one too many"])

    def test_rename_merges_and_delete_removes(self):
        saved = fresh()
        study.set_tags(saved, 1, ["a"])
        study.set_tags(saved, 2, ["b"])
        study.rename_tag(saved, "A", "b")
        self.assertEqual(saved.tags, {"b": [1, 2]})
        study.delete_tag(saved, "B")
        self.assertEqual(saved.tags, {})
        with self.assertRaises(ValidationError):
            study.delete_tag(saved, "b")

    def test_narrow_by_tag_and_mark(self):
        saved = fresh()
        study.set_tags(saved, 1, ["a"], marked=True)
        study.set_tags(saved, 2, ["a"])
        study.set_tags(saved, 3, ["b"], marked=True)
        rows = [{"number": number} for number in (1, 2, 3, 4)]
        numbers = lambda **options: [row["number"] for row in study.narrow(rows, saved, **options)]
        self.assertEqual(
            (numbers(tags=["A"]), numbers(marked=True), numbers(tags=["a", "b"], marked=True), numbers()),
            ([1, 2], [1, 3], [1, 3], [1, 2, 3, 4]),
        )

    def test_the_payload_lists_boxes_marks_tags_stats_and_totals(self):
        saved = fresh()
        study.record(saved, "cards", 1, study.GOOD)
        study.record(saved, "practice", 2, study.WRONG)
        study.set_tags(saved, 1, ["a"], marked=True)
        data = study.payload(saved)
        self.assertEqual(data["boxes"], {"1": 2, "2": 1})
        self.assertEqual((data["marked"], data["tags"]), ([1], {"a": [1]}))
        self.assertEqual(data["stats"], {"1": {"cards": [1, 0, 0]}, "2": {"practice": [0, 0, 1]}})
        self.assertEqual(data["totals"], {"practice": [0, 0, 1], "exam": [0, 0, 0], "cards": [1, 0, 0]})
