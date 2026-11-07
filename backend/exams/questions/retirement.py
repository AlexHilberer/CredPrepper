from exams.store import lifecycle, questions
from exams.store.records import now_iso

MAX_REASON = 2000


def set_retired(question, user, retired, reason=""):
    """The question stays in the table, but the exam's content (and so its PDFs) changes."""
    question.retired = retired
    question.retired_by, question.retired_at, question.retired_reason = (
        (user.username, now_iso(), reason.strip()[:MAX_REASON]) if retired else ("", "", "")
    )
    questions.save_question(question)
    lifecycle.recount(question.exam)
