from rest_framework import generics

from .models import Launch
from .serializers import LaunchSerializer, LaunchSummarySerializer


def published():
    return (Launch.objects.filter(is_published=True, product__is_active=True)
            .select_related("product__category").prefetch_related("product__images"))


class LaunchList(generics.ListAPIView):
    """Published launches, newest first. The home page's “New drop” banner reads the first one."""
    serializer_class = LaunchSummarySerializer
    pagination_class = None

    def get_queryset(self):
        return published()[:12]


class LaunchDetail(generics.RetrieveAPIView):
    serializer_class = LaunchSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return published().prefetch_related("chapters", "specs", "photos")
