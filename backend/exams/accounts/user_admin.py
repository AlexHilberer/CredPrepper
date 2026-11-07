from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts import user_cleanup
from exams.accounts.permissions import IsAppAdmin
from exams.store import catalog
from exams.store import users as user_store
from exams.store.records import ROLES


class UserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ROLES, required=False)
    maintained_exams = serializers.ListField(child=serializers.CharField(), required=False)

    def validate_role(self, role):
        if self.context["user"].id == self.context["request"].user.id and role != self.context["user"].role:
            raise serializers.ValidationError("You cannot change your own role.")
        return role

    def validate_maintained_exams(self, slugs):
        known = {exam.slug for exam in catalog.list_exams()}
        unknown = [slug for slug in slugs if slug not in known]
        if unknown:
            raise serializers.ValidationError(f"Unknown exams: {', '.join(unknown)}.")
        return sorted(set(slugs))


def listed_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.shown_name,
        "role": user.role,
        "maintained_exams": sorted(user.maintained_exams),
        "last_seen_at": user.last_seen_at or None,
    }


class UserList(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        return Response([listed_user(user) for user in user_store.list_users()])


class UserUpdate(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def patch(self, request, pk):
        user = user_store.get_user(pk)
        if user is None:
            raise NotFound("User not found.")
        serializer = UserUpdateSerializer(data=request.data, partial=True, context={"request": request, "user": user})
        serializer.is_valid(raise_exception=True)
        changes = serializer.validated_data

        def apply(stored):
            stored.role = changes.get("role", stored.role)
            stored.maintained_exams = changes.get("maintained_exams", stored.maintained_exams)

        return Response(listed_user(user_store.update_user(pk, apply)))

    def delete(self, request, pk):
        user = user_store.get_user(pk)
        if user is None:
            raise NotFound("User not found.")
        if user.id == request.user.id:
            raise ValidationError({"detail": "You cannot delete yourself."})
        reason = user_cleanup.blocking_reason(user)
        if reason:
            raise ValidationError({"detail": reason})
        user_cleanup.delete_user(user)
        return Response(status=204)
