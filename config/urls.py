from django.contrib import admin
from django.urls import include, path
from lager.auth_views import WarehouseLoginView, WarehouseLogoutView


urlpatterns = [
    path("login/", WarehouseLoginView.as_view(), name="login"),
    path("logout/", WarehouseLogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("", include("lager.urls")),
]
