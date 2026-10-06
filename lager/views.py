from decimal import Decimal, InvalidOperation
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .models import (
    Aktivitaet,
    Artikel,
    Geraet,
    Lagerbewegung,
    Projekt,
)


MAX_BESTAND = Decimal("9999999999.99")


BEREICHE = {
    "goeppingen": {
        "titel": "Göppingen",
        "modell": Artikel,
        "mengen_spalte": 3,
        "spalten": (
            "Bezeichnung",
            "Einheit",
            "Stück",
            "Vorräte / Maschinen",
            "Lagerort",
            "Bezug",
        ),
    },
    "geraete": {
        "titel": "Geräte",
        "modell": Geraet,
        "mengen_spalte": 5,
        "spalten": (
            "Gerätebezeichnung",
            "Bezug",
            "Lagerort",
            "Typ",
            "Menge",
            "Inventarnummer",
            "Serien-/Gerätenummer",
            "Hersteller/Lieferant",
            "Zustand",
            "EK",
            "Summe",
            "Division",
            "Jahr",
        ),
    },
}


def format_decimal(value):
    if value is None:
        return "—"

    text = format(
        value.normalize(),
        "f",
    )

    return text.replace(
        ".",
        ",",
    )


def format_menge(
    objekt,
    mit_einheit=False,
):
    if objekt.menge is None:
        return "—"

    menge = format_decimal(
        objekt.menge
    )

    if (
        mit_einheit
        and hasattr(objekt, "einheit")
        and objekt.einheit
    ):
        return (
            f"{menge} "
            f"{objekt.einheit}"
        )

    return menge


def build_zeile(
    objekt,
    bereich,
):
    if bereich == "geraete":
        werte = (
            objekt.bezeichnung,
            objekt.bezug or "—",
            (
                objekt.lagerort.name
                if objekt.lagerort
                else "—"
            ),
            objekt.typ or "—",
            format_menge(
                objekt,
                mit_einheit=False,
            ),
            objekt.inventarnummer or "—",
            objekt.seriennummer or "—",
            objekt.hersteller_lieferant or "—",
            objekt.get_zustand_display(),
            (
                format_decimal(objekt.ek)
                if objekt.ek is not None
                else "—"
            ),
            (
                format_decimal(objekt.summe)
                if objekt.summe is not None
                else "—"
            ),
            objekt.division or "—",
            objekt.jahr or "—",
        )

        return {
            "artikel": None,
            "geraet": objekt,
            "objekt": objekt,
            "werte": werte,
        }

    werte = (
        objekt.bezeichnung,
        objekt.einheit or "—",
        format_menge(objekt),
        objekt.gruppe or "—",
        (
            objekt.lagerort.name
            if objekt.lagerort
            else "—"
        ),
        objekt.bezug or "—",
    )

    return {
        "artikel": objekt,
        "geraet": None,
        "objekt": objekt,
        "werte": werte,
    }


def get_filterwerte(
    request,
    bereich,
):
    suche = request.GET.get(
        "q",
        "",
    ).strip()

    lagerort = request.GET.get(
        "lagerort",
        "",
    ).strip()

    bezug = request.GET.get(
        "bezug",
        "",
    ).strip()

    gruppe = request.GET.get(
        "gruppe",
        "",
    ).strip()

    zustand = request.GET.get(
        "zustand",
        "",
    ).strip()

    division = request.GET.get(
        "division",
        "",
    ).strip()

    if bereich == "goeppingen":
        zustand = ""
        division = ""

    if bereich == "geraete":
        gruppe = ""

    return (
        suche,
        lagerort,
        bezug,
        gruppe,
        zustand,
        division,
    )


def get_gefilterte_objekte(
    request,
    bereich,
):
    if bereich not in BEREICHE:
        raise Http404(
            "Bereich nicht gefunden"
        )

    (
        suche,
        lagerort,
        bezug,
        gruppe,
        zustand,
        division,
    ) = get_filterwerte(
        request,
        bereich,
    )

    if bereich == "goeppingen":
        queryset = (
            Artikel.objects
            .select_related(
                "lagerort"
            )
        )

        if suche:
            queryset = queryset.filter(
                Q(
                    bezeichnung__icontains=suche
                )
                | Q(
                    einheit__icontains=suche
                )
                | Q(
                    gruppe__icontains=suche
                )
                | Q(
                    bezug__icontains=suche
                )
                | Q(
                    lagerort__name__icontains=suche
                )
            )

        if lagerort:
            queryset = queryset.filter(
                lagerort__name=lagerort
            )

        if bezug:
            queryset = queryset.filter(
                bezug=bezug
            )

        if gruppe:
            queryset = queryset.filter(
                gruppe=gruppe
            )

    else:
        queryset = (
            Geraet.objects
            .select_related(
                "lagerort"
            )
        )

        if suche:
            queryset = queryset.filter(
                Q(
                    bezeichnung__icontains=suche
                )
                | Q(
                    bezug__icontains=suche
                )
                | Q(
                    typ__icontains=suche
                )
                | Q(
                    inventarnummer__icontains=suche
                )
                | Q(
                    seriennummer__icontains=suche
                )
                | Q(
                    hersteller_lieferant__icontains=suche
                )
                | Q(
                    division__icontains=suche
                )
                | Q(
                    lagerort__name__icontains=suche
                )
            )

        if lagerort:
            queryset = queryset.filter(
                lagerort__name=lagerort
            )

        if bezug:
            queryset = queryset.filter(
                bezug=bezug
            )

        if zustand:
            queryset = queryset.filter(
                zustand=zustand
            )

        if division:
            queryset = queryset.filter(
                division=division
            )

    return queryset.order_by(
        models.F(
            "import_zeile"
        ).asc(
            nulls_last=True
        ),
        "pk",
    )


def json_fehler(
    text,
    status=400,
):
    return JsonResponse(
        {
            "ok": False,
            "fehler": text,
        },
        status=status,
    )


def parse_menge(value):
    if value is None:
        return None

    text = (
        str(value)
        .strip()
        .replace(" ", "")
        .replace(",", ".")
    )

    if not text:
        return None

    try:
        menge = Decimal(text)

    except (
        InvalidOperation,
        ValueError,
    ):
        return None

    if not menge.is_finite():
        return None

    return menge


def projektbestand(
    projekt,
    artikel,
):
    summen = (
        Lagerbewegung.objects
        .filter(
            projekt=projekt,
            artikel=artikel,
        )
        .aggregate(
            entnommen=models.Sum(
                "menge",
                filter=Q(
                    aktion=(
                        Lagerbewegung
                        .Aktion
                        .ENTNEHMEN
                    )
                ),
            ),
            zurueckgegeben=models.Sum(
                "menge",
                filter=Q(
                    aktion=(
                        Lagerbewegung
                        .Aktion
                        .ZURUECKGEBEN
                    )
                ),
            ),
        )
    )

    entnommen = (
        summen["entnommen"]
        or Decimal("0")
    )

    zurueckgegeben = (
        summen["zurueckgegeben"]
        or Decimal("0")
    )

    return (
        entnommen
        - zurueckgegeben
    )
def projekt_materialien(
    projekt,
):
    bewegungen = (
        Lagerbewegung.objects
        .filter(
            projekt=projekt,
            aktion__in=[
                Lagerbewegung
                .Aktion
                .ENTNEHMEN,
                Lagerbewegung
                .Aktion
                .ZURUECKGEBEN,
            ],
        )
        .values(
            "artikel_id",
            "artikel__bezeichnung",
            "artikel__einheit",
        )
        .annotate(
            ausgegeben=models.Sum(
                "menge",
                filter=Q(
                    aktion=(
                        Lagerbewegung
                        .Aktion
                        .ENTNEHMEN
                    )
                ),
            ),
            zurueck=models.Sum(
                "menge",
                filter=Q(
                    aktion=(
                        Lagerbewegung
                        .Aktion
                        .ZURUECKGEBEN
                    )
                ),
            ),
        )
        .order_by(
            "artikel__bezeichnung"
        )
    )

    ergebnis = []

    for zeile in bewegungen:
        ausgegeben = (
            zeile["ausgegeben"]
            or Decimal("0")
        )

        zurueck = (
            zeile["zurueck"]
            or Decimal("0")
        )

        aktuell = (
            ausgegeben
            - zurueck
        )

        if aktuell <= 0:
            continue

        einheit = (
            zeile[
                "artikel__einheit"
            ]
            or ""
        )

        ergebnis.append(
            {
                "artikel_id": (
                    zeile[
                        "artikel_id"
                    ]
                ),
                "bezeichnung": (
                    zeile[
                        "artikel__bezeichnung"
                    ]
                ),
                "ausgegeben": (
                    format_decimal(
                        ausgegeben
                    )
                ),
                "zurueck": (
                    format_decimal(
                        zurueck
                    )
                ),
                "aktuell": (
                    format_decimal(
                        aktuell
                    )
                ),
                "einheit": einheit,
            }
        )

    return ergebnis


def aktivitaet_menge_speichern(
    request,
    artikel,
    vorher,
    nachher,
):
    Aktivitaet.objects.create(
        benutzer=request.user,
        benutzername=(
            request.user
            .get_username()
        ),
        aktion=(
            Aktivitaet
            .Aktion
            .MENGE
        ),
        artikel=artikel,
        geraet=None,
        bezeichnung=artikel.bezeichnung,
        lagerort=(
            artikel.lagerort.name
            if artikel.lagerort
            else ""
        ),
        einheit=(
            artikel.einheit
            or ""
        ),
        vorher=vorher,
        nachher=nachher,
    )


def lagerbewegung_speichern(
    request,
    artikel,
    aktion,
    menge,
    vorher,
    nachher,
    projekt=None,
    notiz="",
):
    return Lagerbewegung.objects.create(
        artikel=artikel,
        projekt=projekt,
        aktion=aktion,
        menge=menge,
        einheit=(
            artikel.einheit
            or ""
        ),
        bestand_vorher=vorher,
        bestand_nachher=nachher,
        benutzer=request.user,
        benutzername=(
            request.user
            .get_username()
        ),
        notiz=notiz,
    )


def projekt_aktualisieren(
    projekt,
    user,
):
    if projekt is None:
        return

    projekt.zuletzt_geaendert_von = (
        user
    )

    projekt.save(
        update_fields=[
            "zuletzt_geaendert_von",
            "aktualisiert_am",
        ]
    )


@require_POST
def menge_aendern(
    request,
    bereich,
    artikel_id,
    aktion,
):
    if not request.user.is_authenticated:
        if (
            request.headers.get(
                "x-requested-with"
            )
            == "XMLHttpRequest"
        ):
            return json_fehler(
                "Bitte erneut anmelden.",
                status=401,
            )

        return redirect_to_login(
            reverse(
                "lager:bereich",
                kwargs={
                    "bereich": bereich,
                },
            )
        )

    if bereich != "goeppingen":
        raise Http404(
            "Bestandsänderungen sind "
            "nur für Göppingen verfügbar."
        )

    if not request.user.has_perm(
        "lager.change_artikel"
    ):
        return json_fehler(
            (
                "Keine Berechtigung "
                "zur Bestandsänderung."
            ),
            status=403,
        )

    if aktion not in {
        "plus",
        "minus",
    }:
        raise Http404(
            "Aktion nicht gefunden"
        )

    with transaction.atomic():
        eligible = Artikel.objects.filter(
            pk=artikel_id,
            menge__isnull=False,
        )

        delta = (
            Decimal("1")
            if aktion == "plus"
            else Decimal("-1")
        )

        if aktion == "minus":
            eligible = eligible.filter(
                menge__gte=1
            )

        else:
            eligible = eligible.filter(
                menge__lte=(
                    MAX_BESTAND
                    - Decimal("1")
                )
            )

        changed = eligible.update(
            menge=(
                models.F("menge")
                + delta
            ),
            aktualisiert_am=(
                timezone.now()
            ),
        )

        if not changed:
            return json_fehler(
                (
                    "Menge nicht änderbar: "
                    "Artikel fehlt, Menge "
                    "unklar oder "
                    "Bestandsgrenze erreicht. "
                    "Bitte Seite aktualisieren."
                ),
                status=409,
            )

        artikel = get_object_or_404(
            Artikel.objects
            .select_related(
                "lagerort"
            ),
            pk=artikel_id,
        )

        vorher = (
            artikel.menge
            - delta
        )

        nachher = artikel.menge

        lagerbewegung_speichern(
            request=request,
            artikel=artikel,
            aktion=(
                Lagerbewegung
                .Aktion
                .KORREKTUR
            ),
            menge=Decimal("1"),
            vorher=vorher,
            nachher=nachher,
            notiz=(
                "Schnelländerung "
                f"{'+1' if aktion == 'plus' else '-1'}"
            ),
        )

        aktivitaet_menge_speichern(
            request=request,
            artikel=artikel,
            vorher=vorher,
            nachher=nachher,
        )

    if (
        request.headers.get(
            "x-requested-with"
        )
        == "XMLHttpRequest"
    ):
        return JsonResponse(
            {
                "ok": True,
                "menge": format_menge(
                    artikel,
                    mit_einheit=True,
                ),
                "kann_reduzieren": (
                    artikel.menge >= 1
                ),
                "kann_erhoehen": (
                    artikel.menge
                    <= (
                        MAX_BESTAND
                        - Decimal("1")
                    )
                ),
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
        ziel = (
            f"{ziel}?"
            f"{return_query}"
        )

    return redirect(ziel)


@require_POST
def bewegung_erfassen(
    request,
    bereich,
    artikel_id,
):
    if not request.user.is_authenticated:
        if (
            request.headers.get(
                "x-requested-with"
            )
            == "XMLHttpRequest"
        ):
            return json_fehler(
                "Bitte erneut anmelden.",
                status=401,
            )

        return redirect_to_login(
            reverse(
                "lager:bereich",
                kwargs={
                    "bereich": bereich,
                },
            )
        )

    if bereich != "goeppingen":
        raise Http404(
            "Lagerbewegungen sind "
            "nur für Göppingen verfügbar."
        )

    if not request.user.has_perm(
        "lager.add_lagerbewegung"
    ):
        return json_fehler(
            (
                "Keine Berechtigung "
                "für Lagerbewegungen."
            ),
            status=403,
        )

    aktion = request.POST.get(
        "aktion",
        "",
    ).strip()

    erlaubte_aktionen = {
        Lagerbewegung
        .Aktion
        .ENTNEHMEN,
        Lagerbewegung
        .Aktion
        .ZURUECKGEBEN,
        Lagerbewegung
        .Aktion
        .KORREKTUR,
    }

    if aktion not in erlaubte_aktionen:
        return json_fehler(
            "Ungültige Aktion."
        )

    menge = parse_menge(
        request.POST.get(
            "menge"
        )
    )

    if menge is None:
        return json_fehler(
            (
                "Bitte eine gültige "
                "Menge eingeben."
            )
        )

    if (
        aktion
        == Lagerbewegung
        .Aktion
        .KORREKTUR
    ):
        if menge < 0:
            return json_fehler(
                (
                    "Der neue Bestand "
                    "darf nicht negativ sein."
                )
            )

        if menge > MAX_BESTAND:
            return json_fehler(
                (
                    "Der eingegebene "
                    "Bestand ist zu groß."
                )
            )

    else:
        if menge <= 0:
            return json_fehler(
                (
                    "Die Menge muss "
                    "größer als 0 sein."
                )
            )

    projekt_id = request.POST.get(
        "projekt",
        "",
    ).strip()

    notiz = request.POST.get(
        "notiz",
        "",
    ).strip()

    projekt = None

    with transaction.atomic():
        artikel = get_object_or_404(
            Artikel.objects
            .select_for_update()
            .select_related(
                "lagerort"
            ),
            pk=artikel_id,
        )

        if artikel.menge is None:
            return json_fehler(
                (
                    "Für diesen Artikel "
                    "ist keine eindeutige "
                    "Bestandsmenge gespeichert."
                ),
                status=409,
            )

        vorher = artikel.menge

        if aktion in {
            Lagerbewegung
            .Aktion
            .ENTNEHMEN,

            Lagerbewegung
            .Aktion
            .ZURUECKGEBEN,
        }:
            if not projekt_id:
                return json_fehler(
                    (
                        "Für diese Aktion "
                        "muss ein Projekt "
                        "gewählt werden."
                    )
                )

            try:
                projekt = (
                    Projekt.objects
                    .select_for_update()
                    .get(
                        pk=projekt_id
                    )
                )

            except (
                Projekt.DoesNotExist,
                ValueError,
            ):
                return json_fehler(
                    "Projekt nicht gefunden."
                )

        if (
            aktion
            == Lagerbewegung
            .Aktion
            .ENTNEHMEN
        ):
            if (
                projekt.status
                != Projekt.Status.AKTIV
            ):
                return json_fehler(
                    (
                        "Material kann nur "
                        "an ein aktives "
                        "Projekt ausgegeben "
                        "werden."
                    ),
                    status=409,
                )

            if menge > vorher:
                return json_fehler(
                    (
                        "Nicht genügend "
                        "Bestand vorhanden."
                    ),
                    status=409,
                )

            nachher = (
                vorher
                - menge
            )

            bewegungsmenge = menge

        elif (
            aktion
            == Lagerbewegung
            .Aktion
            .ZURUECKGEBEN
        ):
            auf_projekt = projektbestand(
                projekt,
                artikel,
            )

            if menge > auf_projekt:
                return json_fehler(
                    (
                        "Auf diesem Projekt "
                        "befindet sich nicht "
                        "genügend Material "
                        "für diese Rückgabe."
                    ),
                    status=409,
                )

            nachher = (
                vorher
                + menge
            )

            if nachher > MAX_BESTAND:
                return json_fehler(
                    (
                        "Bestandsgrenze "
                        "würde überschritten."
                    ),
                    status=409,
                )

            bewegungsmenge = menge

        elif (
            aktion
            == Lagerbewegung
            .Aktion
            .KORREKTUR
        ):
            nachher = menge

            bewegungsmenge = abs(
                nachher
                - vorher
            )

            if bewegungsmenge == 0:
                return json_fehler(
                    (
                        "Der neue Bestand "
                        "entspricht bereits "
                        "dem aktuellen Bestand."
                    ),
                    status=409,
                )

        else:
            return json_fehler(
                "Ungültige Aktion."
            )

        artikel.menge = nachher

        artikel.save(
            update_fields=[
                "menge",
                "aktualisiert_am",
            ]
        )

        lagerbewegung_speichern(
            request=request,
            artikel=artikel,
            projekt=projekt,
            aktion=aktion,
            menge=bewegungsmenge,
            vorher=vorher,
            nachher=nachher,
            notiz=notiz,
        )

        aktivitaet_menge_speichern(
            request=request,
            artikel=artikel,
            vorher=vorher,
            nachher=nachher,
        )

        projekt_aktualisieren(
            projekt,
            request.user,
        )

        projekt_menge = None

        if projekt is not None:
            projekt_menge = (
                projektbestand(
                    projekt,
                    artikel,
                )
            )

    if (
        request.headers.get(
            "x-requested-with"
        )
        == "XMLHttpRequest"
    ):
        response_data = {
            "ok": True,
            "menge": format_menge(
                artikel,
                mit_einheit=True,
            ),
            "kann_reduzieren": (
                artikel.menge >= 1
            ),
            "kann_erhoehen": (
                artikel.menge
                <= (
                    MAX_BESTAND
                    - Decimal("1")
                )
            ),
            "aktion": aktion,
        }

        if projekt_menge is not None:
            einheit = (
                artikel.einheit
                or ""
            )

            response_data[
                "projekt_menge"
            ] = (
                f"{format_decimal(projekt_menge)} "
                f"{einheit}"
            ).strip()

        return JsonResponse(
            response_data
        )

    return redirect(
        reverse(
            "lager:bereich",
            kwargs={
                "bereich": bereich,
            },
        )
    )
@login_required
def home(
    request,
    bereich="goeppingen",
):
    if bereich not in BEREICHE:
        raise Http404(
            "Bereich nicht gefunden"
        )

    bereich_daten = BEREICHE[
        bereich
    ]

    (
        suche,
        lagerort,
        bezug,
        gruppe,
        zustand,
        division,
    ) = get_filterwerte(
        request,
        bereich,
    )

    if bereich == "goeppingen":
        basis_queryset = (
            Artikel.objects
            .select_related(
                "lagerort"
            )
        )

    else:
        basis_queryset = (
            Geraet.objects
            .select_related(
                "lagerort"
            )
        )

    lagerorte = (
        basis_queryset
        .exclude(
            lagerort__isnull=True
        )
        .exclude(
            lagerort__name=""
        )
        .order_by(
            "lagerort__name"
        )
        .values_list(
            "lagerort__name",
            flat=True,
        )
        .distinct()
    )

    bezuege = (
        basis_queryset
        .exclude(
            bezug=""
        )
        .order_by(
            "bezug"
        )
        .values_list(
            "bezug",
            flat=True,
        )
        .distinct()
    )

    gruppen = ()

    if bereich == "goeppingen":
        gruppen = (
            basis_queryset
            .exclude(
                gruppe=""
            )
            .order_by(
                "gruppe"
            )
            .values_list(
                "gruppe",
                flat=True,
            )
            .distinct()
        )

    zustaende = ()

    if bereich == "geraete":
        zustaende = (
            Geraet.Zustand.choices
        )

    divisionen = ()

    if bereich == "geraete":
        divisionen = (
            basis_queryset
            .exclude(
                division=""
            )
            .order_by(
                "division"
            )
            .values_list(
                "division",
                flat=True,
            )
            .distinct()
        )

    objekt_liste = (
        get_gefilterte_objekte(
            request,
            bereich,
        )
    )

    paginator = Paginator(
        objekt_liste,
        20,
    )

    page_obj = paginator.get_page(
        request.GET.get(
            "page"
        )
    )

    zeilen = [
        build_zeile(
            objekt,
            bereich,
        )
        for objekt
        in page_obj.object_list
    ]

    filter_params = (
        request.GET.copy()
    )

    filter_params.pop(
        "page",
        None,
    )

    aktive_projekte = ()

    bewegungsaktionen = ()

    if bereich == "goeppingen":
        aktive_projekte = (
            Projekt.objects
            .filter(
                status=Projekt.Status.AKTIV
            )
            .order_by(
                "nummer",
                "name",
            )
        )

        bewegungsaktionen = (
            Lagerbewegung
            .Aktion
            .choices
        )

    return render(
        request,
        "lager/home.html",
        {
            "bereiche": BEREICHE,
            "aktiver_bereich": bereich,
            "bereich": bereich_daten,
            "zeilen": zeilen,
            "lagerorte": lagerorte,
            "bezuege": bezuege,
            "gruppen": gruppen,
            "zustaende": zustaende,
            "divisionen": divisionen,
            "suche": suche,
            "gewaehlter_lagerort": (
                lagerort
            ),
            "gewaehlter_bezug": bezug,
            "gewaehlte_gruppe": gruppe,
            "gewaehlter_zustand": zustand,
            "gewaehlte_division": division,
            "anzahl": paginator.count,
            "page_obj": page_obj,
            "filter_query": (
                filter_params.urlencode()
            ),
            "current_query": (
                request.GET.urlencode()
            ),
            "filter_aktiv": bool(
                suche
                or lagerort
                or bezug
                or gruppe
                or zustand
                or division
            ),
            "aktive_projekte": (
                aktive_projekte
            ),
            "bewegungsaktionen": (
                bewegungsaktionen
            ),
        },
    )


@login_required
def projekte(request):
    projekt_liste = (
        Projekt.objects
        .select_related(
            "zuletzt_geaendert_von"
        )
        .all()
    )

    q = request.GET.get(
        "q",
        "",
    ).strip()

    status = request.GET.get(
        "status",
        "",
    ).strip()

    if q:
        projekt_liste = (
            projekt_liste.filter(
                Q(
                    name__icontains=q
                )
                | Q(
                    nummer__icontains=q
                )
                | Q(
                    adresse__icontains=q
                )
            )
        )

    if status in {
        Projekt.Status.AKTIV,
        Projekt.Status.ABGESCHLOSSEN,
    }:
        projekt_liste = (
            projekt_liste.filter(
                status=status
            )
        )

    projekt_zeilen = []

    for projekt in projekt_liste:
        materialien = (
            projekt_materialien(
                projekt
            )
        )

        projekt_zeilen.append(
            {
                "projekt": projekt,
                "material_anzahl": (
                    len(materialien)
                ),
            }
        )

    paginator = Paginator(
        projekt_zeilen,
        20,
    )

    page_obj = paginator.get_page(
        request.GET.get(
            "page"
        )
    )

    params = request.GET.copy()

    params.pop(
        "page",
        None,
    )

    return render(
        request,
        "lager/projekte.html",
        {
            "page_obj": page_obj,
            "q": q,
            "status": status,
            "status_auswahl": (
                Projekt.Status.choices
            ),
            "filter_query": (
                params.urlencode()
            ),
        },
    )


@login_required
def projekt_detail(
    request,
    projekt_id,
):
    projekt = get_object_or_404(
        Projekt.objects
        .select_related(
            "zuletzt_geaendert_von"
        ),
        pk=projekt_id,
    )

    materialien = (
        projekt_materialien(
            projekt
        )
    )

    letzte_bewegungen = (
        Lagerbewegung.objects
        .filter(
            projekt=projekt
        )
        .select_related(
            "artikel",
            "benutzer",
        )
        .order_by(
            "-erstellt_am",
            "-pk",
        )[:50]
    )

    return render(
        request,
        "lager/projekt_detail.html",
        {
            "projekt": projekt,
            "materialien": materialien,
            "material_anzahl": (
                len(materialien)
            ),
            "letzte_bewegungen": (
                letzte_bewegungen
            ),
        },
    )


@login_required
def export_excel(
    request,
    bereich,
):
    if bereich not in BEREICHE:
        raise Http404(
            "Bereich nicht gefunden"
        )

    objekt_liste = list(
        get_gefilterte_objekte(
            request,
            bereich,
        )
    )

    wb = Workbook()
    ws = wb.active

    ws.title = (
        BEREICHE[
            bereich
        ][
            "titel"
        ]
    )

    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    headers = list(
        BEREICHE[
            bereich
        ][
            "spalten"
        ]
    )

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="153447",
    )

    header_font = Font(
        color="FFFFFF",
        bold=True,
    )

    imported_font = Font(
        color="008000",
    )

    thin_green = Side(
        style="thin",
        color="D5E9DD",
    )

    for (
        col_index,
        header,
    ) in enumerate(
        headers,
        start=1,
    ):
        cell = ws.cell(
            row=1,
            column=col_index,
            value=header,
        )

        cell.fill = header_fill
        cell.font = header_font

        cell.alignment = Alignment(
            horizontal="left",
            vertical="center",
        )

    ws.row_dimensions[
        1
    ].height = 24

    for (
        row_index,
        objekt,
    ) in enumerate(
        objekt_liste,
        start=2,
    ):
        values = build_zeile(
            objekt,
            bereich,
        )[
            "werte"
        ]

        for (
            col_index,
            value,
        ) in enumerate(
            values,
            start=1,
        ):
            cell = ws.cell(
                row=row_index,
                column=col_index,
                value=value,
            )

            cell.font = imported_font

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

            cell.border = Border(
                bottom=thin_green
            )

    ws.auto_filter.ref = (
        f"A1:"
        f"{get_column_letter(len(headers))}"
        f"{max(ws.max_row, 1)}"
    )

    widths = []

    for (
        col_index,
        header,
    ) in enumerate(
        headers,
        start=1,
    ):
        max_length = len(
            str(header)
        )

        for row_index in range(
            2,
            ws.max_row + 1,
        ):
            value = ws.cell(
                row=row_index,
                column=col_index,
            ).value

            if value is not None:
                max_length = max(
                    max_length,
                    len(
                        str(value)
                    ),
                )

        widths.append(
            min(
                max(
                    max_length + 3,
                    12,
                ),
                42,
            )
        )

    for (
        col_index,
        width,
    ) in enumerate(
        widths,
        start=1,
    ):
        ws.column_dimensions[
            get_column_letter(
                col_index
            )
        ].width = width

    output = BytesIO()

    wb.save(
        output
    )

    output.seek(0)

    timestamp = (
        timezone
        .localtime()
        .strftime(
            "%Y-%m-%d_%H-%M"
        )
    )

    dateiname = (
        f"NOLE_"
        f"{BEREICHE[bereich]['titel']}_"
        f"{timestamp}.xlsx"
    )

    response = HttpResponse(
        output.getvalue(),
        content_type=(
            "application/"
            "vnd.openxmlformats-"
            "officedocument."
            "spreadsheetml.sheet"
        ),
    )

    response[
        "Content-Disposition"
    ] = (
        f'attachment; '
        f'filename="{dateiname}"'
    )

    return response


@login_required
def artikel_detail(
    request,
    artikel_id,
):
    artikel = get_object_or_404(
        Artikel.objects
        .select_related(
            "lagerort"
        ),
        pk=artikel_id,
    )

    letzte_aktivitaeten = (
        Aktivitaet.objects
        .filter(
            artikel=artikel
        )
        .select_related(
            "benutzer"
        )
        .order_by(
            "-erstellt_am",
            "-pk",
        )[:8]
    )

    letzte_bewegungen = (
        Lagerbewegung.objects
        .filter(
            artikel=artikel
        )
        .select_related(
            "projekt",
            "benutzer",
        )
        .order_by(
            "-erstellt_am",
            "-pk",
        )[:20]
    )

    return render(
        request,
        "lager/artikel_detail.html",
        {
            "artikel": artikel,
            "bereich_key": (
                "goeppingen"
            ),
            "bereich_titel": (
                "Göppingen"
            ),
            "menge_anzeige": (
                format_menge(
                    artikel,
                    mit_einheit=True,
                )
            ),
            "einheit_anzeige": (
                artikel.einheit
                or "—"
            ),
            "letzte_aktivitaeten": (
                letzte_aktivitaeten
            ),
            "letzte_bewegungen": (
                letzte_bewegungen
            ),
        },
    )


@login_required
def geraet_detail(
    request,
    geraet_id,
):
    geraet = get_object_or_404(
        Geraet.objects
        .select_related(
            "lagerort"
        ),
        pk=geraet_id,
    )

    letzte_aktivitaeten = (
        Aktivitaet.objects
        .filter(
            geraet=geraet
        )
        .select_related(
            "benutzer"
        )
        .order_by(
            "-erstellt_am",
            "-pk",
        )[:8]
    )

    return render(
        request,
        "lager/geraet_detail.html",
        {
            "geraet": geraet,
            "bereich_key": "geraete",
            "bereich_titel": "Geräte",
            "menge_anzeige": (
                format_menge(
                    geraet,
                    mit_einheit=False,
                )
            ),
            "zustand_anzeige": (
                geraet.get_zustand_display()
            ),
            "letzte_aktivitaeten": (
                letzte_aktivitaeten
            ),
        },
    )


@login_required
def aktivitaeten(request):
    liste = (
        Aktivitaet.objects
        .select_related(
            "benutzer",
            "artikel",
            "geraet",
        )
        .all()
    )

    alle = request.user.has_perm(
        "lager.view_all_aktivitaet"
    )

    if not alle:
        liste = liste.filter(
            benutzer=request.user
        )

    q = request.GET.get(
        "q",
        "",
    ).strip()

    bereich = request.GET.get(
        "bereich",
        "",
    ).strip()

    aktion = request.GET.get(
        "aktion",
        "",
    ).strip()

    von = request.GET.get(
        "von",
        "",
    ).strip()

    bis = request.GET.get(
        "bis",
        "",
    ).strip()

    if q:
        liste = liste.filter(
            Q(
                bezeichnung__icontains=q
            )
            | Q(
                benutzername__icontains=q
            )
            | Q(
                lagerort__icontains=q
            )
        )

    if bereich == "goeppingen":
        liste = liste.filter(
            artikel__isnull=False
        )

    elif bereich == "geraete":
        liste = liste.filter(
            geraet__isnull=False
        )

    elif bereich:
        raise Http404(
            "Bereich nicht gefunden"
        )

    if aktion:
        erlaubte_aktionen = {
            value
            for (
                value,
                _label,
            )
            in Aktivitaet.Aktion.choices
        }

        if aktion not in erlaubte_aktionen:
            raise Http404(
                "Aktion nicht gefunden"
            )

        liste = liste.filter(
            aktion=aktion
        )

    for value, lookup in [
        (
            von,
            "erstellt_am__date__gte",
        ),
        (
            bis,
            "erstellt_am__date__lte",
        ),
    ]:
        try:
            date = parse_date(
                value
            )

        except ValueError:
            date = None

        if date:
            liste = liste.filter(
                **{
                    lookup: date,
                }
            )

    page = Paginator(
        liste,
        20,
    ).get_page(
        request.GET.get(
            "page"
        )
    )

    params = request.GET.copy()

    params.pop(
        "page",
        None,
    )

    sichtbare_bereiche = (
        (
            "goeppingen",
            "Göppingen",
        ),
        (
            "geraete",
            "Geräte",
        ),
    )

    return render(
        request,
        "lager/aktivitaeten.html",
        {
            "page_obj": page,
            "alle": alle,
            "q": q,
            "gewaehlter_bereich": (
                bereich
            ),
            "aktion": aktion,
            "von": von,
            "bis": bis,
            "filter_query": (
                params.urlencode()
            ),
            "bereiche": (
                sichtbare_bereiche
            ),
            "aktionen": (
                Aktivitaet
                .Aktion
                .choices
            ),
        },
    )