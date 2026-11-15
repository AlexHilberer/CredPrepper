from exams.ai import embeddings
from exams.store import lifecycle, questions


def settle(question, embed=False):
    """What follows a stored change: the exam's counts and version, and with `embed` the duplicate-check vector."""
    lifecycle.recount(question.exam)
    if embed:
        embeddings.refresh_later(question)


def commit_question(question, embed=False):
    questions.save_question(question)
    settle(question, embed)
