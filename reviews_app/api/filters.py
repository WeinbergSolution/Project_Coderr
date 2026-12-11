"""Filters for review endpoints."""

from django import forms
from django_filters import rest_framework as filters

from reviews_app.models import Review


class IntegerFilter(filters.NumberFilter):
    """Filter values using integer validation."""

    field_class = forms.IntegerField


class ReviewFilter(filters.FilterSet):
    """Filter reviews by business user and reviewer identifiers."""

    business_user_id = IntegerFilter(
        field_name="business_user_id",
        lookup_expr="exact",
        min_value=1,
    )
    reviewer_id = IntegerFilter(
        field_name="reviewer_id",
        lookup_expr="exact",
        min_value=1,
    )

    class Meta:
        """Define the supported review filters."""

        model = Review
        fields = (
            "business_user_id",
            "reviewer_id",
        )
