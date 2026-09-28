from uuid import uuid4

from .store import catalog, questions
from .store.records import STATUS_UNVERIFIED, STATUS_VERIFIED, Panel, Question, now_iso

NUMBER_ATTEMPTS = 5


def apply_content(question, exam, cleaned, user):
    """Copy validated content onto a question; any change sends it back to review."""
    panel = cleaned["panel"]
    if cleaned["new_panel"]:
        panel_id = uuid4().hex[:16]
        panel = Panel(exam=exam.slug, id=panel_id, ref=f"user/{panel_id}", created_by=user.username, **cleaned["new_panel"])
        catalog.save_panel(panel)
    question.type, question.stem = cleaned["type"], cleaned["stem"]
    question.explanation, question.answer_text, question.payload = cleaned["explanation"], cleaned["answer_text"], cleaned["payload"]
    question.area_id = cleaned["area"]["id"]
    question.panel_id, question.panel_kind = (panel.id, panel.kind) if panel else ("", "")
    question.status = STATUS_UNVERIFIED
    question.verified_by = question.verified_at = ""


def create_submission(exam, cleaned, user):
    """Save a validated question as unverified, numbered after the exam's last question."""
    for _ in range(NUMBER_ATTEMPTS):
        question = Question(exam=exam.slug, number=questions.next_number(exam.slug), type=cleaned["type"], created_by=user.username)
        apply_content(question, exam, cleaned, user)
        try:
            questions.create_question(question)
        except questions.QuestionNumberTaken:
            continue
        catalog.recount(exam.slug)
        return question
    raise RuntimeError(f"Could not find a free question number in {exam.slug}")


def update_submission(question, exam, cleaned, user):
    apply_content(question, exam, cleaned, user)
    question.updated_by, question.updated_at = user.username, now_iso()
    questions.save_question(question)
    catalog.recount(exam.slug)
    return question


def verify_question(question, user):
    question.status, question.verified_by, question.verified_at = STATUS_VERIFIED, user.username, now_iso()
    questions.save_question(question)
    catalog.recount(question.exam)
    return question
