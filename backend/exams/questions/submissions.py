from uuid import uuid4

from exams.accounts.permissions import Permissions
from exams.core.exceptions import TemporarilyUnavailable
from exams.questions import source_pages
from exams.questions.saving import commit_question, settle
from exams.store import panels as panel_store
from exams.store import questions
from exams.store.records import STATUS_UNVERIFIED, STATUS_VERIFIED, Panel, Question, now_iso

NUMBER_ATTEMPTS = 5


def new_panel_of(exam, cleaned, user):
    """The panel the submission asks for (not saved yet), or None."""
    if not cleaned["new_panel"]:
        return None
    panel_id = uuid4().hex[:16]
    return Panel(exam=exam.slug, id=panel_id, ref=f"user/{panel_id}", created_by=user.username, **cleaned["new_panel"])


def apply_content(question, cleaned, panel):
    """Copy validated content onto a question; any change sends it back to review."""
    question.type, question.stem = cleaned["type"], cleaned["stem"]
    question.explanation, question.answer_text, question.payload = (
        cleaned["explanation"],
        cleaned["answer_text"],
        cleaned["payload"],
    )
    question.area_id = cleaned["area"]["id"]
    question.panel_id, question.panel_kind = (panel.id, panel.kind) if panel else ("", "")
    question.status = STATUS_UNVERIFIED
    question.verified_by = question.verified_at = ""


def save_with_panel(cleaned, exam, user, save):
    """Run `save(panel)` with the question's panel; a panel written for it is removed again if saving fails."""
    new_panel = new_panel_of(exam, cleaned, user)
    if new_panel:
        panel_store.save_panel(new_panel)
    try:
        return save(new_panel or cleaned["panel"])
    except Exception:
        if new_panel:
            panel_store.delete_panel(exam.slug, new_panel.id)
        raise


def create_submission(exam, cleaned, user):
    """Save a validated question as unverified, numbered after the exam's last question."""

    def save(panel):
        for _ in range(NUMBER_ATTEMPTS):
            question = Question(
                exam=exam.slug, number=questions.next_number(exam.slug), type=cleaned["type"], created_by=user.username
            )
            apply_content(question, cleaned, panel)
            try:
                questions.create_question(question)
            except questions.QuestionNumberTaken:
                continue
            return question
        raise TemporarilyUnavailable(f"Could not reserve a question number in {exam.slug}; try again.")

    question = save_with_panel(cleaned, exam, user, save)
    settle(question, embed=True)
    return question


def update_submission(question, exam, cleaned, user):
    """Save an edit; the question goes back to review unless a maintainer of the exam made it, which verifies it."""

    def save(panel):
        apply_content(question, cleaned, panel)
        question.updated_by, question.updated_at = user.username, now_iso()
        if Permissions(user).can_maintain(exam.slug):
            question.status, question.verified_by, question.verified_at = STATUS_VERIFIED, user.username, now_iso()
            question.previous = {}
            source_pages.release(question)
        questions.save_question(question)

    save_with_panel(cleaned, exam, user, save)
    settle(question, embed=True)
    return question


def unverify_question(question):
    """Send a verified question back to review (an unverified one stays as it is)."""
    question.status, question.verified_by, question.verified_at = STATUS_UNVERIFIED, "", ""
    commit_question(question)
    return question


def verify_question(question, user):
    question.status, question.verified_by, question.verified_at = STATUS_VERIFIED, user.username, now_iso()
    question.previous = {}
    source_pages.release(question)
    commit_question(question)
    return question
