from django.urls import path

from . import views


app_name = "lager"


urlpatterns = [
    path(
        "aktivitaeten/",
        views.aktivitaeten,
        name="aktivitaeten",
    ),

    path(
        "projekte/",
        views.projekte,
        name="projekte",
    ),

    path(
        "projekte/<int:projekt_id>/",
        views.projekt_detail,
        name="projekt_detail",
    ),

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
        "artikel/<int:artikel_id>/",
        views.artikel_detail,
        name="artikel_detail",
    ),

    path(
        "geraet/<int:geraet_id>/",
        views.geraet_detail,
        name="geraet_detail",
    ),

    path(
        "bestand/<slug:bereich>/export/excel/",
        views.export_excel,
        name="export_excel",
    ),

    path(
        (
            "bestand/<slug:bereich>/"
            "artikel/<int:artikel_id>/"
            "menge/<str:aktion>/"
        ),
        views.menge_aendern,
        name="menge_aendern",
    ),

    path(
        (
            "bestand/<slug:bereich>/"
            "artikel/<int:artikel_id>/"
            "bewegung/"
        ),
        views.bewegung_erfassen,
        name="bewegung_erfassen",
    ),
]