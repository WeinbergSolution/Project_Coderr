"""Permissions for offer and offer detail endpoints."""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from auth_app.models import Profile


class IsBusinessUserOrReadOnly(BasePermission):
    """Allow public reads and offer creation by business users."""

    message = "Only business users can create offers."

    def has_permission(self, request, view):
        """Check whether the user can access or create offers."""
        if request.method in SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            return False
        return Profile.objects.filter(
            user=request.user,
            type=Profile.ProfileType.BUSINESS,
        ).exists()


class IsOfferOwnerOrReadOnly(BasePermission):
    """Allow offer modifications only by the offer owner."""

    message = "You can only modify your own offers."

    def has_object_permission(self, request, view, obj):
        """Check whether the user owns the requested offer."""
        if request.method in SAFE_METHODS:
            return True
        return obj.user_id == request.user.pk
