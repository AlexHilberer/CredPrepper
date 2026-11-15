from exams.questions import source_pages
from exams.questions.saving import commit_question
from exams.store.records import now_iso

MAX_REASON = 2000


def set_retired(question, user, retired, reason=""):
    """The question stays in the table, but the exam's content (and so its PDFs) changes."""
    question.retired = retired
    question.retired_by, question.retired_at, question.retired_reason = (
        (user.username, now_iso(), reason.strip()[:MAX_REASON]) if retired else ("", "", "")
    )
    commit_question(question)


def set_deleted(question, user, deleted):
    question.deleted_at, question.deleted_by = (now_iso(), user.username) if deleted else ("", "")
    if deleted:
        source_pages.release(question)
    commit_question(question)
