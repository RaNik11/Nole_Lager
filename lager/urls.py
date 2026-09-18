from django.urls import path

from . import views


app_name = "lager"

urlpatterns = [
    path('aktivitaeten/', views.aktivitaeten, name='aktivitaeten'),
    path(
        "",
        views.home,
        name="home",
    ),
    path(
        "bestand/<slug:bereich>/",
        views.home,
        name="bereich",
    ),
    path(
        "bestand/<slug:bereich>/artikel/<int:artikel_id>/menge/<str:aktion>/",
        views.menge_aendern,
        name="menge_aendern",
    ),
]
