"""Корневая маршрутизация проекта FestCity."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from .health import health

admin.site.site_header = "FestCity — администрация"
admin.site.site_title = "FestCity Admin"
admin.site.index_title = "Управление данными фестивалей"

urlpatterns = [
    path("healthz/", health, name="health"),
    path("admin/", admin.site.urls),
    path("", include("homepage.urls")),
    path("venues/", include("venues.urls")),
    path("festivals/", include("festivals.urls")),
]

if settings.DEBUG:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
    # В режиме разработки Django раздаёт загруженные медиафайлы.
    urlpatterns += static(
        settings.MEDIA_URL, document_root=settings.MEDIA_ROOT
    )

handler404 = "homepage.views.page_not_found"
