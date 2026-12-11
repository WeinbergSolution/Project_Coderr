"""Pagination configuration for offer list endpoints."""

from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination


class OfferPagination(PageNumberPagination):
    """Provide configurable pagination for the offer list."""

    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_page_size(self, request):
        """Validate and return the requested page size."""
        value = request.query_params.get(self.page_size_query_param)
        if value is None:
            return self.page_size
        try:
            page_size = int(value)
        except ValueError:
            raise ValidationError({"page_size": "Enter a valid integer."})
        if not 1 <= page_size <= self.max_page_size:
            raise ValidationError(
                {"page_size": "Page size must be between 1 and 100."}
            )
        return page_size
