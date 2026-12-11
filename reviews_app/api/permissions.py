"""Permissions for review endpoints."""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from auth_app.models import Profile


class IsCustomerOrReadOnly(BasePermission):
    """Allow authenticated reads and review creation by customers."""

    message = "Only customers can create reviews."

    def has_permission(self, request, view):
        """Check authentication and customer permissions."""
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return Profile.objects.filter(
            user=request.user,
            type=Profile.ProfileType.CUSTOMER,
        ).exists()


class IsReviewerOrReadOnly(BasePermission):
    """Restrict review modifications to the original reviewer."""

    message = "You can only modify your own reviews."

    def has_object_permission(self, request, view, obj):
        """Check whether the authenticated user owns the review."""
        if request.method in SAFE_METHODS:
            return True
        return obj.reviewer_id == request.user.pk
