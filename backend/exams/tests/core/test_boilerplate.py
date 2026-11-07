from unittest import mock

from django.test import SimpleTestCase, override_settings

from exams.ai.foundry import EmbeddingUnavailable
from exams.ai.similarity_text import similarity_text, stem_text
from exams.core import boilerplate
from exams.imports.matching import scenario

PREAMBLE = """Note: This question is part of a series of questions that present the same scenario. Each question in the series
contains a unique solution that might meet the stated goals. Some question sets might have more than one correct
solution, while others might not have a correct solution.

After you answer a question in this section, you will NOT be able to return to it. As a result, these questions will not
appear in the review screen."""
SCENARIO = """You have a Fabric eventstream that loads data into a table named Bike_Location in a KQL database. The table
contains the following columns:

BikepointID -

Street -

You need to apply transformation and filter logic to prepare the data for consumption. The solution must return
data for a neighbourhood named Sands End when No_Bikes is at least 15."""
CASE_STUDY = """Contoso, Ltd. is an online retail company that wants to modernize its analytics platform by moving to Fabric. The company plans to begin using Fabric for marketing analytics.

The data engineers perform the ingestion, transformation, and loading of data. They prefer to use Python or SQL to transform the data."""


class BoilerplateTests(SimpleTestCase):
    def test_the_series_preamble_is_removed_whatever_the_line_breaks(self):
        self.assertEqual(
            " ".join(boilerplate.strip_boilerplate(PREAMBLE + "\n\n" + SCENARIO).split("\n\n")[0].split()),
            " ".join(SCENARIO.split("\n\n")[0].split()),
        )
        self.assertNotIn("series of questions", boilerplate.strip_boilerplate(PREAMBLE + "\n\n" + SCENARIO))
        self.assertNotIn("review screen", boilerplate.strip_boilerplate(PREAMBLE + "\n\n" + SCENARIO))

    def test_small_wording_differences_do_not_matter(self):
        changed = PREAMBLE.replace("the same scenario", "the same scenarios").replace(
            "unique solution", "unique solutions"
        )
        self.assertNotIn("series of questions", boilerplate.strip_boilerplate(changed + "\n\n" + SCENARIO))

    def test_a_question_without_boilerplate_is_returned_as_it_is(self):
        self.assertIs(boilerplate.strip_boilerplate(SCENARIO), SCENARIO)

    def test_code_and_tables_are_left_alone(self):
        text = PREAMBLE + "\n\n```kusto\nTable | where x == 1\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |"
        stripped = boilerplate.strip_boilerplate(text)
        self.assertIn("```kusto\nTable | where x == 1\n```", stripped)
        self.assertIn("| a | b |", stripped)

    def test_the_case_study_intro_is_removed(self):
        intro = (
            "This is a case study. Case studies are not timed separately. You can use as much exam "
            "time as you would like to complete each case.\n\nContoso is a company."
        )
        self.assertEqual(boilerplate.strip_boilerplate(intro), "Contoso is a company.")

    def test_a_question_that_only_mentions_a_series_is_not_touched(self):
        text = "Which feature lets you plot a series of questions answered by users over time?"
        self.assertEqual(boilerplate.strip_boilerplate(text), text)

    def test_near_copies_of_a_known_case_study_paragraph_are_dropped(self):
        known = boilerplate.known_paragraphs([CASE_STUDY])
        text = (
            CASE_STUDY.split("\n\n")[0].replace("online retail company", "online retail business")
            + "\n\nYou need to recommend a solution."
        )
        self.assertEqual(boilerplate.drop_known(text, known), "You need to recommend a solution.")
        self.assertEqual(boilerplate.drop_known(text, known, keep_last=2), text)
        self.assertEqual(boilerplate.drop_known(SCENARIO, known), SCENARIO)

    def test_a_scenario_with_its_tables_written_out_is_the_same_as_one_that_shows_them_as_pictures(self):
        prose = boilerplate.words(
            "You have a KQL database that contains two tables named Stream and Reference. Stream "
            "contains streaming data in the following format. Reference contains reference data. "
            "Both tables contain millions of rows. You need to reduce how long it takes to run "
            "the queryset."
        )
        written_out = boilerplate.words(
            "You have a KQL database that contains two tables named Stream and Reference. Stream "
            "contains streaming data in the following format. | Column name | Data type | "
            "Timestamp Datetime GeoLocation Dynamic Temperature Decimal DeviceId Int DeviceName "
            "String. Reference contains reference data. Both tables contain millions of rows. "
            "You need to reduce how long it takes to run the queryset."
        )
        self.assertLess(boilerplate.overlap(prose, written_out), 0.8)
        self.assertTrue(boilerplate.same_text(prose, written_out))
        self.assertFalse(
            boilerplate.same_text(
                prose,
                boilerplate.words(
                    "Fabrikam runs a pipeline that copies files from storage every night and "
                    "must retry failed copies and alert the team when two runs fail in a row."
                ),
            )
        )

    def test_a_short_text_inside_a_long_one_does_not_count(self):
        self.assertFalse(
            boilerplate.same_text(
                boilerplate.words("a short scenario text"),
                boilerplate.words(
                    "a short scenario text that sits inside a much longer text with many other words in it"
                ),
            )
        )

    def test_html_case_studies_are_read_as_text(self):
        known = boilerplate.known_paragraphs(["<p>" + CASE_STUDY.split("\n\n")[0] + "</p>"])
        self.assertEqual(boilerplate.drop_known(CASE_STUDY.split("\n\n")[0], known), "")

    def test_the_embedding_text_ignores_the_preamble(self):
        self.assertEqual(stem_text(PREAMBLE + "\n\n" + SCENARIO), stem_text(SCENARIO))
        payload = {"choices": [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}], "answers": ["A"]}
        self.assertEqual(
            similarity_text("multiple_choice", PREAMBLE + "\n\n" + SCENARIO, "", payload),
            similarity_text("multiple_choice", SCENARIO, "", payload),
        )


@override_settings(FOUNDRY_ENDPOINT="fake")
class ScenarioComparisonTests(SimpleTestCase):
    QUESTION = (
        "You need to recommend a method to populate the product data into the lakehouse "
        "layers.\n\nWhat should you recommend for each layer?"
    )

    def test_a_paraphrase_of_the_case_study_is_dropped_and_the_question_stays(self):
        paraphrase = (
            "Contoso is an online retail company that wants to modernize its analytics platform by "
            "moving to Fabric and begins using Fabric for marketing analytics."
        )
        stems = scenario.comparison_stems([paraphrase + "\n\n" + self.QUESTION], [CASE_STUDY])
        self.assertEqual(stems, [self.QUESTION])

    def test_the_last_paragraphs_stay_even_when_they_resemble_the_case_study(self):
        similar_question = (
            "The data engineers perform the ingestion, transformation, and loading of data and "
            "prefer to use Python or SQL to transform the data."
        )
        stems = scenario.comparison_stems(
            [
                "First part of the question that is not background at all, but a long enough paragraph.\n\n"
                + similar_question
                + "\n\nWhat should you do?"
            ],
            [CASE_STUDY],
        )
        self.assertIn("What should you do?", stems[0])
        self.assertIn(similar_question, stems[0])

    def test_without_case_studies_only_the_boilerplate_goes(self):
        self.assertEqual(scenario.comparison_stems([PREAMBLE + "\n\n" + self.QUESTION]), [self.QUESTION])

    def test_when_the_model_is_unavailable_the_text_comparison_still_applies(self):
        copy = CASE_STUDY.split("\n\n")[0]
        with mock.patch("exams.ai.embeddings.embed_texts", side_effect=EmbeddingUnavailable("down")):
            stems = scenario.comparison_stems(
                [
                    copy
                    + "\n\nA paragraph that is long enough to be a candidate for comparison by meaning, really.\n\n"
                    + self.QUESTION
                ],
                [CASE_STUDY],
            )
        self.assertNotIn("Contoso", stems[0])
        self.assertIn("A paragraph that is long enough", stems[0])
