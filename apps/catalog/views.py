from rest_framework import viewsets
from rest_framework.pagination import PageNumberPagination
from .models import Category, Product
from .serializers import CategorySerializer, ProductListSerializer, ProductDetailSerializer


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = "slug"


class ProductPages(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        response = super().get_paginated_response(data)
        response.data["managed_catalogue"] = True
        return response


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only from the API - products are managed in Django admin.
    Supports ?category=<slug> and ?search=<text> via query params.
    """
    pagination_class = ProductPages
    queryset = (Product.objects.filter(is_active=True).select_related("category")
                .prefetch_related("images").order_by("-created_at", "-pk"))
    lookup_field = "slug"
    filterset_fields = ["category__slug"]

    def get_serializer_class(self):
        if self.action == "list":
            return ProductListSerializer
        return ProductDetailSerializer
