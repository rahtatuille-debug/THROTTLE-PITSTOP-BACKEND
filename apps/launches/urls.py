from django.urls import path

from .views import LaunchDetail, LaunchList

urlpatterns = [
    path("launches/", LaunchList.as_view(), name="launch-list"),
    path("launches/<slug:slug>/", LaunchDetail.as_view(), name="launch-detail"),
]
