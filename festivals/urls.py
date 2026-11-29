from django.urls import path

from . import views

app_name = "festivals"

urlpatterns = [
    path("", views.festivals, name="list"),
    path("statistics/", views.statistics, name="statistics"),
    path("create/", views.festival_create, name="create"),
    path("<int:festival_id>/edit/", views.festival_update, name="update"),
    path("<int:festival_id>/cancel/", views.festival_cancel, name="cancel"),
    path("<int:festival_id>/", views.festival_detail, name="detail"),
]
