from django.urls import path

from . import views

app_name = "festivals"

urlpatterns = [
    path("", views.FestivalListView.as_view(), name="list"),
    path("statistics/", views.StatisticsView.as_view(), name="statistics"),
    path("create/", views.FestivalCreateView.as_view(), name="create"),
    path(
        "<int:festival_id>/edit/",
        views.FestivalUpdateView.as_view(),
        name="update",
    ),
    path("<int:festival_id>/cancel/", views.festival_cancel, name="cancel"),
    path(
        "<int:festival_id>/",
        views.FestivalDetailView.as_view(),
        name="detail",
    ),
]
