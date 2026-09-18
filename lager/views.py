from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.utils import timezone
from django.utils.dateparse import parse_date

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

from .models import Artikel, Aktivitaet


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
    if not request.user.is_authenticated:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'fehler': 'Bitte erneut anmelden.'}, status=401)
        return redirect_to_login(reverse('lager:bereich', kwargs={'bereich': bereich}))
    if not request.user.has_perm('lager.change_artikel'):
        return JsonResponse({'ok': False, 'fehler': 'Keine Berechtigung zur Bestandsänderung.'}, status=403)
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    if aktion not in {"plus", "minus"}:
        raise Http404("Aktion nicht gefunden")

    # UPDATE zuerst: auch SQLite serialisiert damit parallele Schreibzugriffe.
    with transaction.atomic():
        eligible = Artikel.objects.filter(
            pk=artikel_id, bereich=BEREICHE[bereich]['modell_wert'],
            menge__isnull=False,
        )
        delta = Decimal('1') if aktion == 'plus' else Decimal('-1')
        if aktion == 'minus':
            eligible = eligible.filter(menge__gte=1)
        else:
            eligible = eligible.filter(menge__lte=Decimal('9999999998.99'))
        changed = eligible.update(menge=models.F('menge') + delta, aktualisiert_am=timezone.now())
        if not changed:
            return JsonResponse({'ok': False, 'fehler': 'Menge nicht änderbar: Artikel fehlt, Menge unklar oder Bestandsgrenze erreicht. Bitte Seite aktualisieren.'}, status=409)
        artikel = get_object_or_404(
            Artikel.objects.select_related('lagerort'),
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

        Aktivitaet.objects.create(
            benutzer=request.user, benutzername=request.user.get_username(),
            aktion='menge', artikel=artikel, bezeichnung=artikel.bezeichnung,
            bereich=artikel.bereich, lagerort=artikel.lagerort.name,
            einheit=artikel.get_einheit_display(),
            vorher=artikel.menge - delta, nachher=artikel.menge,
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
                "kann_reduzieren": artikel.menge >= 1,
                "kann_erhoehen": artikel.menge <= Decimal('9999999998.99'),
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


@login_required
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


@login_required
def aktivitaeten(request):
    liste = Aktivitaet.objects.all()
    alle = request.user.has_perm('lager.view_all_aktivitaet')
    if not alle:
        liste = liste.filter(benutzer=request.user)
    q = request.GET.get('q', '').strip()
    bereich = request.GET.get('bereich', '')
    aktion = request.GET.get('aktion', '')
    von = request.GET.get('von', '')
    bis = request.GET.get('bis', '')
    if q:
        liste = liste.filter(Q(bezeichnung__icontains=q) | Q(benutzername__icontains=q))
    if bereich:
        liste = liste.filter(bereich=bereich)
    if aktion:
        liste = liste.filter(aktion=aktion)
    for value, lookup in [(von, 'erstellt_am__date__gte'), (bis, 'erstellt_am__date__lte')]:
        try:
            date = parse_date(value)
        except ValueError:
            date = None
        if date:
            liste = liste.filter(**{lookup: date})
    page = Paginator(liste, 10).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'lager/aktivitaeten.html', {
        'page_obj': page, 'alle': alle, 'q': q, 'gewaehlter_bereich': bereich,
        'aktion': aktion, 'von': von, 'bis': bis, 'filter_query': params.urlencode(),
        'bereiche': Artikel.Bereich.choices, 'aktionen': Aktivitaet.Aktion.choices,
    })
