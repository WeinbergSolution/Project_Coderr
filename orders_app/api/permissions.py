"""Permissions for order endpoints."""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from auth_app.models import Profile


class IsCustomerOrReadOnly(BasePermission):
    """Allow authenticated reads and order creation by customers."""

    message = "Only customers can create orders."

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


class IsBusinessUser(BasePermission):
    """Restrict access to authenticated business users."""

    message = "Only business users can update orders."

    def has_permission(self, request, view):
        """Check whether the authenticated user has a business profile."""
        if not request.user.is_authenticated:
            return False
        return Profile.objects.filter(
            user=request.user,
            type=Profile.ProfileType.BUSINESS,
        ).exists()


class IsOrderBusinessOwner(BasePermission):
    """Restrict order modifications to the assigned business user."""

    message = "You can only update orders assigned to you."

    def has_object_permission(self, request, view, obj):
        """Check whether the business user owns the order."""
        return obj.business_user_id == request.user.pk
