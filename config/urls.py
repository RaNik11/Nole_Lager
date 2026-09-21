from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from lager.auth_views import WarehouseLoginView, WarehouseLogoutView


urlpatterns = [
    path(
        "service-worker.js",
        TemplateView.as_view(
            template_name="service-worker.js",
            content_type="application/javascript",
        ),
        name="service_worker",
    ),
    path(
        "login/",
        WarehouseLoginView.as_view(),
        name="login",
    ),
    path(
        "logout/",
        WarehouseLogoutView.as_view(),
        name="logout",
    ),
    path("admin/", admin.site.urls),
    path("", include("lager.urls")),
]
