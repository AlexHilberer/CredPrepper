from app.render import NO_AREA, build_sections, group_questions

from .conftest import EXAM, sample_questions

INLINE_ALL = {"case_study": "inline", "scenario": "inline"}


def test_area_order_follows_exam_areas_and_question_numbers():
    questions = sample_questions() + [{**sample_questions()[0], "id": 9, "number": 9, "area_id": None, "panel": None}]
    groups = group_questions(questions, EXAM["areas"], "area", 1)
    assert [(title, [q["number"] for q in items]) for title, items in groups] == [("Plan", [1, 3, 4, 5]), ("Build", [2]), (NO_AREA, [9])]


def test_random_order_is_reproducible_with_a_seed():
    first = [q["number"] for q in group_questions(sample_questions(), EXAM["areas"], "random", 42)[0][1]]
    again = [q["number"] for q in group_questions(sample_questions(), EXAM["areas"], "random", 42)[0][1]]
    other = [q["number"] for q in group_questions(sample_questions(), EXAM["areas"], "random", 7)[0][1]]
    assert first == again and sorted(first) == [1, 2, 3, 4, 5] and first != other


def test_inline_case_study_is_placed_once_before_its_first_question():
    questions = sample_questions()
    models = {q["id"]: {"id": q["id"]} for q in questions}
    sections, appendix = build_sections(group_questions(questions, EXAM["areas"], "area", 1), models, {7: {"id": 7, "kind_key": "case_study"}}, INLINE_ALL)
    kinds = [entry["kind"] for entry in sections[0]["entries"]]
    assert kinds == ["panel", "question", "question", "question", "question"] and appendix == []
    assert [entry["question"]["sequence"] for section in sections for entry in section["entries"] if entry["kind"] == "question"] == [1, 2, 3, 4, 5]


def test_each_kind_can_be_placed_separately():
    questions = sample_questions()
    questions[1]["panel"] = {"id": 8, "kind": "scenario", "title": "Scenario: Fabrikam", "html": "<p>x</p>", "markdown": ""}
    models = {q["id"]: {"id": q["id"]} for q in questions}
    panels = {7: {"id": 7, "kind_key": "case_study"}, 8: {"id": 8, "kind_key": "scenario"}}
    sections, appendix = build_sections(group_questions(questions, EXAM["areas"], "area", 1), models, panels, {"case_study": "appendix", "scenario": "inline"})
    inline_panels = [entry["panel"]["id"] for section in sections for entry in section["entries"] if entry["kind"] == "panel"]
    assert inline_panels == [8] and [(panel["id"], panel["reference"]) for panel in appendix] == [(7, "A.1")]


def test_appendix_collects_case_studies_in_order_of_first_reference():
    questions = sample_questions()
    scenario = {"id": 8, "kind": "scenario", "title": "Scenario: Fabrikam", "html": "<p>x</p>", "markdown": ""}
    questions[1]["panel"] = scenario
    models = {q["id"]: {"id": q["id"]} for q in questions}
    panels = {7: {"id": 7, "kind_key": "case_study"}, 8: {"id": 8, "kind_key": "scenario"}}
    sections, appendix = build_sections(group_questions(questions, EXAM["areas"], "area", 1), models, panels, {"case_study": "appendix", "scenario": "appendix"})
    assert all(entry["kind"] == "question" for section in sections for entry in section["entries"])
    assert [(panel["id"], panel["reference"]) for panel in appendix] == [(7, "A.1"), (8, "A.2")]
