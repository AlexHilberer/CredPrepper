import re
import subprocess

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_transport

from .conftest import FakeBackend, question

URL = "/export/microsoft/demo-100.pdf"


def client_for(backend):
    app.dependency_overrides[get_transport] = lambda: httpx.MockTransport(backend)
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


def pdf_pages(pdf, tmp_path):
    path = tmp_path / "out.pdf"
    path.write_bytes(pdf)
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout.split("\f")


def test_exports_every_question_type_with_solutions(backend, tmp_path):
    response = client_for(backend).get(URL, params={"solutions": 1, "unverified": 1})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert re.match(r'attachment; filename="DEMO-100_questions_\d{4}-\d{2}-\d{2}\.pdf"', response.headers["content-disposition"])
    text = "\n".join(pdf_pages(response.content, tmp_path))
    for expected in ["DEMO-100", "Demo & Friends", "Contoso", "Berlin", "Solution", "Explanation for 4", "Standard_D4s", "unverified", "Policy A", "image not available"]:
        assert expected in text, expected


def test_without_solutions_no_answers_are_printed(backend, tmp_path):
    response = client_for(backend).get(URL, params={"solutions": 0, "unverified": 1})
    text = "\n".join(pdf_pages(response.content, tmp_path))
    assert not re.search(r"^\s*Solution\s*$", text, re.M)
    assert "Explanation for" not in text and "Policy A" not in text and "not included" in text


def test_filters_are_forwarded_to_the_backend(backend):
    client_for(backend).get(URL, params=[("area", "1"), ("context", "case_study"), ("type", "dropdown"), ("type", "statements")])
    params = backend.requests[1].url.params
    assert (params.get_list("area"), params.get_list("context"), params.get_list("type"), params.get("verified_only")) == (["1"], ["case_study"], ["dropdown", "statements"], "1")


def test_unverified_questions_are_requested_only_when_asked(backend):
    client_for(backend).get(URL, params={"unverified": 1, "type": "multiple_choice"})
    assert "verified_only" not in backend.requests[1].url.params


def test_errors_are_reported_cleanly():
    assert client_for(FakeBackend(is_logged_in=False)).get(URL).status_code == 401
    assert client_for(FakeBackend()).get("/export/google/demo-100.pdf").status_code == 404
    assert client_for(FakeBackend(questions=[])).get(URL).json()["detail"] == "No questions match these filters."
    assert client_for(FakeBackend()).get(URL, params={"order": "chaos"}).status_code == 422


def test_questions_never_split_across_pages(tmp_path):
    questions = []
    for number in range(1, 31):
        filler = " ".join(["Context sentence that adds some length to the stem."] * (number % 9 * 4))
        choices = [{"label": label, "text": f"Option {label} for {number}."} for label in "ABCD"]
        questions.append(question(number, "multiple_choice", {"choices": choices, "answers": ["C"]}, stem=f"Question body {number}. {filler}", explanation=f"Reason closing-{number}."))
    response = client_for(FakeBackend(questions=questions)).get(URL, params={"solutions": 1})
    pages = pdf_pages(response.content, tmp_path)
    page_of = lambda pattern: next(index for index, page in enumerate(pages) if re.search(pattern, page))
    for number in range(1, 31):
        assert page_of(rf"Question {number}\b") == page_of(rf"closing-{number}\.")


def test_a_question_taller_than_a_page_still_compiles_and_spans_pages(tmp_path):
    long_stem = "\n\n".join(f"Paragraph {index} " + "with plenty of words to fill the line nicely " * 8 for index in range(60))
    tall = question(1, "multiple_choice", {"choices": [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}], "answers": ["A"]}, stem=long_stem, explanation="Reason closing-tall.")
    response = client_for(FakeBackend(questions=[tall])).get(URL, params={"solutions": 1})
    assert response.status_code == 200
    pages = pdf_pages(response.content, tmp_path)
    assert next(i for i, page in enumerate(pages) if "Question 1" in page) < next(i for i, page in enumerate(pages) if "closing-tall" in page)


def with_scenario():
    questions = FakeBackend().questions
    questions[1]["panel"] = {"id": 8, "kind": "scenario", "title": "Scenario: Fabrikam", "html": "<p>Fabrikam sells bikes.</p>", "markdown": ""}
    return FakeBackend(questions=questions)


def test_by_default_case_studies_go_to_the_appendix_and_scenarios_stay_with_questions(tmp_path):
    text = "\n".join(pdf_pages(client_for(with_scenario()).get(URL, params={"unverified": 1}).content, tmp_path))
    assert "Appendix: case studies" in text and "Appendix: case studies & scenarios" not in text
    assert re.search(r"Case study\s+A\.1\s+Contoso\s+\(page \d+\)", text)
    assert re.search(r"Scenario\s+Fabrikam\s+\(page \d+\)", text) and not re.search(r"Scenario\s+A\.\d", text)


@pytest.mark.parametrize("case_studies,scenarios,heading", [
    ("inline", "inline", None), ("inline", "appendix", "Appendix: scenarios"), ("appendix", "appendix", "Appendix: case studies & scenarios"),
])
def test_every_placement_combination_compiles(tmp_path, case_studies, scenarios, heading):
    response = client_for(with_scenario()).get(URL, params={"unverified": 1, "case_studies": case_studies, "scenarios": scenarios})
    assert response.status_code == 200
    text = "\n".join(pdf_pages(response.content, tmp_path))
    assert (heading in text) if heading else ("Appendix" not in text)


def test_invalid_placement_is_rejected(backend):
    assert client_for(backend).get(URL, params={"case_studies": "nowhere"}).status_code == 422


def test_drag_and_drop_uses_lettered_items_and_a_target_table(tmp_path):
    drag = [q for q in FakeBackend().questions if q["type"] == "drag_drop"]
    rows = question(9, "drag_drop", {"items": ["Standard", "Intra-class", "Inter-class"], "reuse": False,
                                     "slots": [{"id": "all", "label": "All products", "answer": "Inter-class", "group": "", "index": 0}]})
    response = client_for(FakeBackend(questions=drag + [rows])).get(URL, params={"solutions": 1})
    text = "\n".join(pdf_pages(response.content, tmp_path))
    assert text.count("Items") >= 2 and text.count("Target") >= 4 and text.count("Correct item") == 2
    assert re.search(r"All products\s+C\s+Inter-class", text)
    assert re.search(r"B\s+Short", text)


def test_line_breaks_inside_items_and_answers_still_compile(tmp_path):
    multiline = question(1, "drag_drop", {"items": ["First line\n\nsecond line", "Other"], "reuse": False,
                                          "slots": [{"id": "a", "label": "Target", "answer": "First line\n\nsecond line", "group": "", "index": 0}]})
    response = client_for(FakeBackend(questions=[multiline])).get(URL, params={"solutions": 1})
    assert response.status_code == 200
    assert "First line second line" in "\n".join(pdf_pages(response.content, tmp_path))
