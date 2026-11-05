from app.model import payload_of


def question(payload):
    return {
        "id": "x.1",
        "number": 1,
        "type": "multiple_choice",
        "status": "Verified",
        "stem": "Pick one",
        "explanation": "",
        "answer_text": "",
        "area": None,
        "panel": None,
        "payload": payload,
    }


def test_payload_of_fills_every_missing_key():
    payload = payload_of(question({"choices": [{"label": "A", "text": "x"}], "answers": ["A"]}))
    assert (
        payload["statements"] == []
        and payload["slots"] == []
        and payload["template"] == ""
        and payload["reuse"] is False
    )


def test_fragments_of_a_question_with_a_thin_payload_do_not_crash():
    from app.model import markdown_fragments

    thin = question({"choices": [{"label": "A", "text": "x"}], "answers": ["A"]})
    assert markdown_fragments(thin, True)[("x.1", "choice", 0)] == "x"
