"""Permissions for user profile endpoints."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsProfileOwnerOrReadOnly(BasePermission):
    """Allow profile updates only by the profile owner."""

    message = "You can only modify your own profile."

    def has_object_permission(self, request, view, obj):
        """Check whether the requested profile operation is allowed."""
        if request.method in SAFE_METHODS:
            return True
        return obj.user_id == request.user.pk
