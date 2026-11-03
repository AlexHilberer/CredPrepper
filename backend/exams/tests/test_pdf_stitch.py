from django.test import SimpleTestCase

from exams.bulk_import.pdf_stitch import stitch


def item(kind="question", number=None, stem="", completeness="complete", **fields):
    base = {"kind": kind, "number": number, "title": "", "case_study": "", "boilerplate": "", "stem": stem, "options": [], "answer_site": "", "answer_community": "", "community_share": None, "explanation": "", "topic": "", "question_type": "multiple_choice", "completeness": completeness, "figures": [], "confidence": 0.9, "issues": []}
    return {**base, **fields}


def option(label):
    return {"label": label, "text": f"option {label}"}


class StitchTests(SimpleTestCase):
    def test_the_overlap_copy_with_more_content_wins_and_order_is_kept(self):
        first = [item(number=1, stem="One"), item(number=2, stem="Two", completeness="cut_after", options=[option("A")])]
        second = [item(number=2, stem="Two", options=[option("A"), option("B")], answer_site="B"), item(number=3, stem="Three")]
        questions, _, loose = stitch([first, second])
        self.assertEqual([question["number"] for question in questions], [1, 2, 3])
        self.assertEqual((len(questions[1]["options"]), questions[1]["answer_site"], loose), (2, "B", []))

    def test_a_fragment_without_a_number_is_joined_to_the_question_that_was_cut(self):
        first = [item(number=7, stem="Which two?", completeness="cut_after", options=[option("A"), option("B")])]
        second = [item(stem="more text", options=[option("C"), option("D")], answer_site="AC", completeness="starts_before"), item(number=8, stem="Next")]
        questions, _, loose = stitch([first, second])
        joined = questions[0]
        self.assertEqual((len(joined["options"]), joined["answer_site"], joined["completeness"], loose), (4, "AC", "complete", []))
        self.assertIn("more text", joined["stem"])

    def test_a_fragment_with_nothing_to_join_is_returned_as_loose(self):
        _, _, loose = stitch([[item(stem="orphan", completeness="starts_before")]])
        self.assertEqual(len(loose), 1)

    def test_an_empty_fragment_is_dropped(self):
        self.assertEqual(stitch([[item(stem="  ", completeness="starts_before")]])[2], [])

    def test_running_text_after_a_case_study_continues_it(self):
        panel = item("panel", title="Litware, Inc.", stem="Litware has many offices.", question_type="case_study")
        rest = item(stem="The engineers want to debug the issue and find queries.", completeness="starts_before")
        _, panels, loose = stitch([[panel], [rest]])
        self.assertEqual(loose, [])
        self.assertIn("find queries", panels[0]["stem"])

    def test_a_fragment_that_asks_something_is_not_swallowed_by_the_case_study(self):
        panel = item("panel", title="Litware, Inc.", stem="Litware has many offices.", question_type="case_study")
        asking = item(stem="What will occur the next time Pipeline1 runs?", completeness="starts_before")
        _, panels, loose = stitch([[panel, asking]])
        self.assertEqual(len(loose), 1)
        self.assertNotIn("Pipeline1", panels[0]["stem"])

    def test_a_question_cut_off_at_the_end_is_flagged(self):
        questions, _, _ = stitch([[item(number=1, stem="Half", completeness="cut_after")]])
        self.assertTrue(any("cut off" in issue for issue in questions[0]["issues"]))

    def test_the_same_number_in_another_topic_is_another_question(self):
        questions, _, _ = stitch([[item(number=1, stem="A", topic="Topic 1"), item(number=1, stem="B", topic="Topic 2")]])
        self.assertEqual([question["stem"] for question in questions], ["A", "B"])

    def test_a_case_study_is_kept_once_with_a_specific_title_and_linked_by_mention(self):
        panel = item("panel", title="Litware, Inc.", stem="Litware is a company with many offices and users", question_type="case_study")
        again = item("panel", title="Litware, Inc.", stem="Litware is a company with many offices and users. More detail.", question_type="case_study")
        first = [panel, item(number=1, stem="Q1", case_study="Litware, Inc.")]
        second = [again, item(number=2, stem="Q2", case_study="litware"), item(number=3, stem="Q3")]
        questions, panels, _ = stitch([first, second])
        self.assertEqual(len(panels), 1)
        self.assertIn("More detail", panels[0]["stem"])
        self.assertEqual([question["panel"] for question in questions], ["Litware, Inc.", "Litware, Inc.", None])

    def test_older_reads_name_the_case_study_in_the_issues(self):
        panel = item("panel", title="Litware, Inc.", stem="Litware has many offices.", question_type="case_study")
        old = item(number=1, stem="Q1", issues=["panel: Litware, Inc."])
        old.pop("case_study")
        questions, _, _ = stitch([[panel, old]])
        self.assertEqual(questions[0]["panel"], "Litware, Inc.")

    def test_generic_or_empty_titles_become_specific(self):
        text = item("panel", title="Case study", stem="Fabrikam Inc plans two lakehouses and a warehouse", question_type="case_study")
        short = item("panel", title="", stem="Hi", question_type="scenario")
        _, panels, _ = stitch([[text, short]])
        self.assertEqual(panels[0]["title"], "Fabrikam Inc plans two lakehouses and")
        self.assertEqual(panels[1]["title"], "Scenario 2")

    def test_noise_is_dropped(self):
        questions, panels, loose = stitch([[item("noise", stem="ad")]])
        self.assertEqual((questions, panels, loose), ([], [], []))
