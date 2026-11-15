from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission, IsAuthenticated

from exams.store import catalog
from exams.store.records import STATUS_UNVERIFIED


class Permissions:
    """The user's rights: admins maintain every exam, maintainers the exams they were given."""

    def __init__(self, user):
        self.user = user
        self.is_admin = user.is_authenticated and user.role == "admin"
        self.maintained_slugs = (
            set(user.maintained_exams) if user.is_authenticated and user.role == "maintainer" else set()
        )
        self._maintained_exams = None

    def can_maintain(self, exam_slug):
        return self.is_admin or exam_slug in self.maintained_slugs

    def require_any_maintained(self, message):
        if not self.is_admin and not self.maintained_slugs:
            raise PermissionDenied(message)

    def maintained_exams(self):
        if self._maintained_exams is None:
            exams = catalog.list_exams() if self.is_admin or self.maintained_slugs else []
            self._maintained_exams = (
                exams if self.is_admin else [exam for exam in exams if exam.slug in self.maintained_slugs]
            )
        return self._maintained_exams

    def can_edit_question(self, question):
        is_own_draft = (
            bool(question.created_by)
            and question.created_by == self.user.username
            and question.status == STATUS_UNVERIFIED
        )
        return self.can_maintain(question.exam) or is_own_draft


def require_maintainer(permissions, exam_slug, message):
    if not permissions.can_maintain(exam_slug):
        raise PermissionDenied(message)


def require_admin(request_or_user, message="Only admins can run checks, they cost model time."):
    user = getattr(request_or_user, "user", request_or_user)
    if not user.is_admin:
        raise PermissionDenied(message)


class IsAppAdmin(BasePermission):
    message = "Only admins can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin


class AdminOnlyForWrites:
    """List views stay open to every user; creating needs the admin role."""

    def get_permissions(self):
        return [IsAuthenticated(), IsAppAdmin()] if self.request.method == "POST" else super().get_permissions()
