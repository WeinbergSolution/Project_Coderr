"""Filters for the public offer list endpoint."""

from django import forms
from django_filters import rest_framework as filters

from offers_app.models import Offer


class IntegerFilter(filters.NumberFilter):
    """Filter numeric fields using integer values."""

    field_class = forms.IntegerField


class OfferFilter(filters.FilterSet):
    """Filter offers by creator, minimum price and delivery time."""

    creator_id = IntegerFilter(
        field_name="user_id",
        lookup_expr="exact",
        min_value=1,
    )
    min_price = filters.NumberFilter(
        field_name="min_price",
        lookup_expr="gte",
        min_value=0,
    )
    max_delivery_time = IntegerFilter(
        field_name="min_delivery_time",
        lookup_expr="lte",
        min_value=0,
    )

    class Meta:
        """Define the offer model and available filters."""

        model = Offer
        fields = (
            "creator_id",
            "min_price",
            "max_delivery_time",
        )
