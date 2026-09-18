from decimal import Decimal

from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Artikel


BEREICHE = {
    "aussen": {
        "titel": "Bestand Aussen",
        "modell_wert": Artikel.Bereich.AUSSEN,
        "mengen_spalte": 5,
        "spalten": (
            "Bezeichnung",
            "Bezug",
            "Lagerort",
            "Typ",
            "Menge",
            "Gerätenr.",
            "Hersteller/Lieferant",
            "Funktionsfähig",
            "Defekt",
            "Schrott",
        ),
    },
    "innen": {
        "titel": "Bestand Innen",
        "modell_wert": Artikel.Bereich.INNEN,
        "mengen_spalte": 3,
        "spalten": (
            "Bezeichnung",
            "Einheit",
            "Menge",
            "Vorräte/Maschinen",
            "Lagerort",
            "Bezug",
            "Inventarnummer StB",
        ),
    },
    "werkzeuge": {
        "titel": "Werkzeuge",
        "modell_wert": Artikel.Bereich.WERKZEUGE,
        "mengen_spalte": 5,
        "spalten": (
            "Bezeichnung",
            "Bezug",
            "Lagerort",
            "Typ",
            "Menge",
            "Inventarnummer",
            "Serien-/Gerätenummer",
            "Hersteller/Lieferant",
            "Funktionsfähig",
            "Defekt",
            "Schrott",
        ),
    },
    "fehlende": {
        "titel": "Fehlende",
        "modell_wert": Artikel.Bereich.FEHLENDE,
        "mengen_spalte": 3,
        "spalten": (
            "Bezeichnung",
            "Einheit",
            "Menge",
            "Vorräte/Maschinen",
            "Lagerort",
            "Bezug",
            "Inventarnummer StB",
        ),
    },
}


def get_markierungen(artikel):
    markierungen = {}
    prefix = "Zustandsmarkierungen aus Excel:\n"

    if artikel.notiz.startswith(prefix):
        for line in artikel.notiz[len(prefix):].splitlines():
            name, separator, value = line.partition(":")

            if separator:
                markierungen[name.strip()] = value.strip()

    if not markierungen:
        status_spalten = {
            Artikel.Zustand.FUNKTIONSFAEHIG: "funktfähig",
            Artikel.Zustand.DEFEKT: "defekt",
            Artikel.Zustand.SCHROTT: "schrott",
        }

        spalte = status_spalten.get(artikel.zustand)

        if spalte:
            markierungen[spalte] = "+"

    return markierungen


def get_einheit(artikel):
    if artikel.einheit == Artikel.Einheit.SONSTIGES:
        return "Nicht angegeben / unklar"

    return artikel.get_einheit_display()


def format_decimal(value):
    if value is None:
        return "—"

    text = format(value.normalize(), "f")

    return text.replace(".", ",")


def format_menge(artikel, mit_einheit=False):
    if artikel.menge is None:
        return artikel.mengenangabe_original or "—"

    menge = format_decimal(artikel.menge)

    if mit_einheit:
        return f"{menge} {artikel.get_einheit_display()}"

    return menge


def build_zeile(artikel, bereich):
    if bereich == "aussen":
        markierungen = get_markierungen(artikel)

        werte = (
            artikel.bezeichnung,
            artikel.bezug or "—",
            artikel.lagerort.name,
            artikel.typ or "—",
            format_menge(
                artikel,
                mit_einheit=True,
            ),
            artikel.geraetenummer or "—",
            artikel.hersteller_lieferant or "—",
            markierungen.get("funktfähig", "—"),
            markierungen.get("defekt", "—"),
            markierungen.get("schrott", "—"),
        )

    elif bereich == "werkzeuge":
        markierungen = get_markierungen(artikel)

        werte = (
            artikel.bezeichnung,
            artikel.bezug or "—",
            artikel.lagerort.name,
            artikel.typ or "—",
            format_menge(
                artikel,
                mit_einheit=True,
            ),
            artikel.inventarnummer or "—",
            artikel.geraetenummer or "—",
            artikel.hersteller_lieferant or "—",
            markierungen.get("funktfähig", "—"),
            markierungen.get("defekt", "—"),
            markierungen.get("schrott", "—"),
        )

    else:
        werte = (
            artikel.bezeichnung,
            get_einheit(artikel),
            format_menge(artikel),
            artikel.typ or "—",
            artikel.lagerort.name,
            artikel.bezug or "—",
            artikel.inventarnummer or "—",
        )

    return {
        "artikel": artikel,
        "werte": werte,
    }


@require_POST
def menge_aendern(
    request,
    bereich,
    artikel_id,
    aktion,
):
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    if aktion not in {"plus", "minus"}:
        raise Http404("Aktion nicht gefunden")

    with transaction.atomic():
        artikel = get_object_or_404(
            Artikel.objects.select_for_update(),
            pk=artikel_id,
            bereich=BEREICHE[bereich]["modell_wert"],
        )

        if artikel.menge is None:
            return JsonResponse(
                {
                    "ok": False,
                    "fehler": (
                        "Die Menge kann nicht automatisch "
                        "geändert werden."
                    ),
                },
                status=400,
            )

        if aktion == "plus":
            artikel.menge += Decimal("1")

        elif artikel.menge > 0:
            artikel.menge -= Decimal("1")

        artikel.save(
            update_fields=[
                "menge",
                "aktualisiert_am",
            ]
        )

    mit_einheit = bereich in {
        "aussen",
        "werkzeuge",
    }

    if (
        request.headers.get("x-requested-with")
        == "XMLHttpRequest"
    ):
        return JsonResponse(
            {
                "ok": True,
                "menge": format_menge(
                    artikel,
                    mit_einheit=mit_einheit,
                ),
                "kann_reduzieren": artikel.menge > 0,
            }
        )

    ziel = reverse(
        "lager:bereich",
        kwargs={
            "bereich": bereich,
        },
    )

    return_query = request.POST.get(
        "return_query",
        "",
    )

    if return_query:
        ziel = f"{ziel}?{return_query}"

    return redirect(ziel)


def home(request, bereich="aussen"):
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    bereich_daten = BEREICHE[bereich]

    suche = request.GET.get("q", "").strip()
    lagerort = request.GET.get("lagerort", "").strip()
    typ = request.GET.get("typ", "").strip()

    basis_queryset = (
        Artikel.objects
        .filter(
            bereich=bereich_daten["modell_wert"]
        )
        .select_related("lagerort")
    )

    lagerorte = (
        basis_queryset
        .exclude(lagerort__name="")
        .order_by("lagerort__name")
        .values_list(
            "lagerort__name",
            flat=True,
        )
        .distinct()
    )

    typen = (
        basis_queryset
        .exclude(typ="")
        .order_by("typ")
        .values_list(
            "typ",
            flat=True,
        )
        .distinct()
    )

    artikel_liste = basis_queryset

    if suche:
        artikel_liste = artikel_liste.filter(
            Q(bezeichnung__icontains=suche)
            | Q(bezug__icontains=suche)
            | Q(typ__icontains=suche)
            | Q(inventarnummer__icontains=suche)
            | Q(geraetenummer__icontains=suche)
            | Q(
                hersteller_lieferant__icontains=suche
            )
            | Q(
                mengenangabe_original__icontains=suche
            )
        )

    if lagerort:
        artikel_liste = artikel_liste.filter(
            lagerort__name=lagerort
        )

    if typ:
        artikel_liste = artikel_liste.filter(
            typ=typ
        )

    artikel_liste = artikel_liste.order_by(
        models.F("import_zeile").asc(
            nulls_last=True
        ),
        "pk",
    )

    paginator = Paginator(
        artikel_liste,
        10,
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    zeilen = [
        build_zeile(
            artikel,
            bereich,
        )
        for artikel in page_obj.object_list
    ]

    filter_params = request.GET.copy()
    filter_params.pop("page", None)

    return render(
        request,
        "lager/home.html",
        {
            "bereiche": BEREICHE,
            "aktiver_bereich": bereich,
            "bereich": bereich_daten,
            "zeilen": zeilen,
            "lagerorte": lagerorte,
            "typen": typen,
            "suche": suche,
            "gewaehlter_lagerort": lagerort,
            "gewaehlter_typ": typ,
            "anzahl": paginator.count,
            "page_obj": page_obj,
            "filter_query": (
                filter_params.urlencode()
            ),
            "current_query": (
                request.GET.urlencode()
            ),
            "filter_aktiv": bool(
                suche or lagerort or typ
            ),
        },
    )