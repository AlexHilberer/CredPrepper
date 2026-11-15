from types import SimpleNamespace

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from exams.questions import browse
from exams.questions.lookups import exam_ref, group_by_exam, verified_rows
from exams.questions.model_shapes import QUESTION_SHAPES
from exams.questions.params import choice
from exams.questions.problems import problem_filter
from exams.questions.schema.strict import DEFAULTS, ITEM_DEFAULTS
from exams.store.records import STATUS_UNVERIFIED, STATUS_VERIFIED


def request_with(**params):
    return SimpleNamespace(query_params=params)


class ParamTests(SimpleTestCase):
    def test_choice_returns_the_default_or_a_valid_value_and_refuses_others(self):
        self.assertEqual(choice(request_with(), "kind", ("a", "b"), "a"), "a")
        self.assertEqual(choice(request_with(kind="b"), "kind", ("a", "b"), "a"), "b")
        with self.assertRaises(ValidationError) as caught:
            choice(request_with(kind="c"), "kind", ("a", "b"), "a")
        self.assertEqual(str(caught.exception.detail["kind"]), "Choose one of ['a', 'b'].")

    def test_problem_filter_validates_problem_and_state(self):
        self.assertEqual(problem_filter(request_with()), ("", "open"))
        self.assertEqual(problem_filter(request_with(problem="no_area", state="all")), ("no_area", "all"))
        for params in ({"problem": "x"}, {"state": "x"}):
            with self.assertRaises(ValidationError):
                problem_filter(request_with(**params))


class RowHelperTests(SimpleTestCase):
    rows = [
        {"exam": "b", "number": 2, "created_at": "1", "status": STATUS_VERIFIED},
        {"exam": "a", "number": 9, "created_at": "2", "status": STATUS_UNVERIFIED},
        {"exam": "b", "number": 1, "created_at": "3", "status": STATUS_VERIFIED},
    ]
    exams = {"a": SimpleNamespace(code="Z"), "b": SimpleNamespace(code="Y")}

    def test_sorted_rows_orders_unverified_by_age_and_the_rest_by_exam_code(self):
        by_age = browse.sorted_rows(self.rows, "unverified", self.exams)
        self.assertEqual([row["created_at"] for row in by_age], ["1", "2", "3"])
        by_code = browse.sorted_rows(self.rows, "all", self.exams)
        self.assertEqual([(row["exam"], row["number"]) for row in by_code], [("b", 1), ("b", 2), ("a", 9)])

    def test_group_by_exam_and_verified_rows(self):
        self.assertEqual({slug: len(rows) for slug, rows in group_by_exam(self.rows).items()}, {"b": 2, "a": 1})
        self.assertEqual([row["number"] for row in verified_rows(self.rows)], [2, 1])

    def test_exam_ref_names_the_exam_and_its_provider(self):
        exam = SimpleNamespace(slug="az-900", code="AZ-900", provider="microsoft")
        self.assertEqual(exam_ref(exam), {"exam_slug": "az-900", "exam_code": "AZ-900", "provider_slug": "microsoft"})


class SpecDerivedTests(SimpleTestCase):
    def test_the_strict_defaults_and_model_shapes_follow_the_spec_order(self):
        self.assertEqual(list(DEFAULTS["dropdown"]), ["layout", "template", "blanks"])
        self.assertEqual(DEFAULTS["matching"]["reuse"], False)
        self.assertEqual(ITEM_DEFAULTS["targets"], {"id": "", "label": "", "correct": ""})
        self.assertEqual(
            list(QUESTION_SHAPES["dropdown"]["properties"]),
            ["type", "text", "explanation", "layout", "template", "blanks"],
        )
