from .store import catalog, questions
from .store.records import now_iso

MAX_REASON = 2000


def set_retired(question, user, retired, reason=""):
    """Retire or reactivate a question; it stays in the table, but the exam's content (and PDFs) change."""
    question.retired = retired
    question.retired_by, question.retired_at, question.retired_reason = (user.username, now_iso(), reason.strip()[:MAX_REASON]) if retired else ("", "", "")
    questions.save_question(question)
    catalog.recount(question.exam)
