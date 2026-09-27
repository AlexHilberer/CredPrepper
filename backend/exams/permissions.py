from .models import Exam, Profile, Question


def role_of(user):
    if user.is_superuser:
        return Profile.Role.ADMIN
    try:
        return user.profile.role
    except Profile.DoesNotExist:
        return Profile.Role.USER


def display_name(user):
    return user.first_name or user.username


def is_admin(user):
    return user.is_authenticated and role_of(user) == Profile.Role.ADMIN


class Permissions:
    """The user's rights, computed once per request so serializers don't query per question."""

    def __init__(self, user):
        self.user = user
        self.is_admin = is_admin(user)
        is_maintainer = user.is_authenticated and role_of(user) == Profile.Role.MAINTAINER
        self.maintained_exam_ids = set(user.maintained_exams.values_list("id", flat=True)) if is_maintainer else set()

    def can_maintain(self, exam_id):
        return self.is_admin or exam_id in self.maintained_exam_ids

    def maintained_exams(self):
        return Exam.objects.all() if self.is_admin else Exam.objects.filter(id__in=self.maintained_exam_ids)

    def can_edit_question(self, question):
        is_own_draft = question.created_by_id == self.user.id and question.status == Question.Status.UNVERIFIED
        return self.can_maintain(question.exam_id) or is_own_draft
