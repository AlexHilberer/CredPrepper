from .store import catalog


class Permissions:
    """The user's rights: admins maintain every exam, maintainers the exams they were given."""

    def __init__(self, user):
        self.user = user
        self.is_admin = user.is_authenticated and user.role == "admin"
        self.maintained_slugs = set(user.maintained_exams) if user.is_authenticated and user.role == "maintainer" else set()
        self._maintained_exams = None

    def can_maintain(self, exam_slug):
        return self.is_admin or exam_slug in self.maintained_slugs

    def maintained_exams(self):
        if self._maintained_exams is None:
            exams = catalog.list_exams() if self.is_admin or self.maintained_slugs else []
            self._maintained_exams = exams if self.is_admin else [exam for exam in exams if exam.slug in self.maintained_slugs]
        return self._maintained_exams

    def can_edit_question(self, question):
        is_own_draft = bool(question.created_by) and question.created_by == self.user.username and question.status == "Unverified"
        return self.can_maintain(question.exam) or is_own_draft
