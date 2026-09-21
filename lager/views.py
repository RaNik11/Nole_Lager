from decimal import Decimal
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

from .models import Artikel, Aktivitaet


BEREICHE = {
    "innen": {
        "titel": "Lager",
        "modell_wert": Artikel.Bereich.INNEN,
        "mengen_spalte": 3,
        "spalten": (
            "Bezeichnung",
            "Einheit",
            "Menge",
            "Kategorie",
            "Lagerort",
            "Bezug",
            "Inventarnummer",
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
}


BESTAND_KATEGORIEN = (
    (Artikel.ArtikelArt.MATERIAL, "Material / Vorräte"),
    (Artikel.ArtikelArt.WERKZEUG, "Maschinen / Werkzeuge"),
    (Artikel.ArtikelArt.UNGEKLAERT, "Ungeklärt"),
)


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
    if bereich == "werkzeuge":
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
            artikel.get_art_display(),
            artikel.lagerort.name,
            artikel.bezug or "—",
            artikel.inventarnummer or "—",
        )

    return {
        "artikel": artikel,
        "werte": werte,
    }


def get_bereich_key(artikel):
    if artikel.bereich == Artikel.Bereich.WERKZEUGE:
        return "werkzeuge"

    return "innen"


def get_filterwerte(request, bereich):
    suche = request.GET.get("q", "").strip()
    lagerort = request.GET.get("lagerort", "").strip()
    typ = request.GET.get("typ", "").strip()
    art = request.GET.get("art", "").strip()

    if bereich != "werkzeuge":
        typ = ""

    if bereich != "innen":
        art = ""

    return suche, lagerort, typ, art


def get_gefilterte_artikel(request, bereich):
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    bereich_daten = BEREICHE[bereich]
    suche, lagerort, typ, art = get_filterwerte(request, bereich)

    if bereich == "innen":
        erlaubte_arten = {
            Artikel.ArtikelArt.MATERIAL,
            Artikel.ArtikelArt.WERKZEUG,
            Artikel.ArtikelArt.UNGEKLAERT,
        }

        if art and art not in erlaubte_arten:
            raise Http404("Kategorie nicht gefunden")

    artikel_liste = (
        Artikel.objects
        .filter(bereich=bereich_daten["modell_wert"])
        .select_related("lagerort")
    )

    if suche:
        artikel_liste = artikel_liste.filter(
            Q(bezeichnung__icontains=suche)
            | Q(bezug__icontains=suche)
            | Q(typ__icontains=suche)
            | Q(inventarnummer__icontains=suche)
            | Q(geraetenummer__icontains=suche)
            | Q(hersteller_lieferant__icontains=suche)
            | Q(mengenangabe_original__icontains=suche)
        )

    if lagerort:
        artikel_liste = artikel_liste.filter(
            lagerort__name=lagerort
        )

    if bereich == "werkzeuge" and typ:
        artikel_liste = artikel_liste.filter(
            typ=typ
        )

    if bereich == "innen" and art:
        artikel_liste = artikel_liste.filter(
            art=art
        )

    return artikel_liste.order_by(
        models.F("import_zeile").asc(nulls_last=True),
        "pk",
    )


@require_POST
def menge_aendern(
    request,
    bereich,
    artikel_id,
    aktion,
):
    if not request.user.is_authenticated:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {
                    "ok": False,
                    "fehler": "Bitte erneut anmelden.",
                },
                status=401,
            )

        return redirect_to_login(
            reverse(
                "lager:bereich",
                kwargs={"bereich": bereich},
            )
        )

    if not request.user.has_perm("lager.change_artikel"):
        return JsonResponse(
            {
                "ok": False,
                "fehler": "Keine Berechtigung zur Bestandsänderung.",
            },
            status=403,
        )

    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    if aktion not in {"plus", "minus"}:
        raise Http404("Aktion nicht gefunden")

    with transaction.atomic():
        eligible = Artikel.objects.filter(
            pk=artikel_id,
            bereich=BEREICHE[bereich]["modell_wert"],
            menge__isnull=False,
        )

        delta = Decimal("1") if aktion == "plus" else Decimal("-1")

        if aktion == "minus":
            eligible = eligible.filter(menge__gte=1)
        else:
            eligible = eligible.filter(
                menge__lte=Decimal("9999999998.99")
            )

        changed = eligible.update(
            menge=models.F("menge") + delta,
            aktualisiert_am=timezone.now(),
        )

        if not changed:
            return JsonResponse(
                {
                    "ok": False,
                    "fehler": (
                        "Menge nicht änderbar: Artikel fehlt, "
                        "Menge unklar oder Bestandsgrenze erreicht. "
                        "Bitte Seite aktualisieren."
                    ),
                },
                status=409,
            )

        artikel = get_object_or_404(
            Artikel.objects.select_related("lagerort"),
            pk=artikel_id,
            bereich=BEREICHE[bereich]["modell_wert"],
        )

        Aktivitaet.objects.create(
            benutzer=request.user,
            benutzername=request.user.get_username(),
            aktion=Aktivitaet.Aktion.MENGE,
            artikel=artikel,
            bezeichnung=artikel.bezeichnung,
            bereich=artikel.bereich,
            lagerort=artikel.lagerort.name,
            einheit=artikel.get_einheit_display(),
            vorher=artikel.menge - delta,
            nachher=artikel.menge,
        )

    mit_einheit = bereich == "werkzeuge"

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(
            {
                "ok": True,
                "menge": format_menge(
                    artikel,
                    mit_einheit=mit_einheit,
                ),
                "kann_reduzieren": artikel.menge >= 1,
                "kann_erhoehen": (
                    artikel.menge
                    <= Decimal("9999999998.99")
                ),
            }
        )

    ziel = reverse(
        "lager:bereich",
        kwargs={"bereich": bereich},
    )

    return_query = request.POST.get("return_query", "")

    if return_query:
        ziel = f"{ziel}?{return_query}"

    return redirect(ziel)


@login_required
def home(request, bereich="innen"):
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    bereich_daten = BEREICHE[bereich]
    suche, lagerort, typ, art = get_filterwerte(request, bereich)

    basis_queryset = (
        Artikel.objects
        .filter(bereich=bereich_daten["modell_wert"])
        .select_related("lagerort")
    )

    lagerorte = (
        basis_queryset
        .exclude(lagerort__name="")
        .order_by("lagerort__name")
        .values_list("lagerort__name", flat=True)
        .distinct()
    )

    typen = ()

    if bereich == "werkzeuge":
        typen = (
            basis_queryset
            .exclude(typ="")
            .order_by("typ")
            .values_list("typ", flat=True)
            .distinct()
        )

    kategorien = BESTAND_KATEGORIEN if bereich == "innen" else ()

    artikel_liste = get_gefilterte_artikel(request, bereich)

    paginator = Paginator(artikel_liste, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    zeilen = [
        build_zeile(artikel, bereich)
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
            "kategorien": kategorien,
            "suche": suche,
            "gewaehlter_lagerort": lagerort,
            "gewaehlter_typ": typ,
            "gewaehlte_art": art,
            "anzahl": paginator.count,
            "page_obj": page_obj,
            "filter_query": filter_params.urlencode(),
            "current_query": request.GET.urlencode(),
            "filter_aktiv": bool(
                suche or lagerort or typ or art
            ),
        },
    )


@login_required
def export_excel(request, bereich):
    if bereich not in BEREICHE:
        raise Http404("Bereich nicht gefunden")

    artikel_liste = list(
        get_gefilterte_artikel(request, bereich)
    )

    wb = Workbook()
    ws = wb.active
    ws.title = BEREICHE[bereich]["titel"]
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    headers = list(BEREICHE[bereich]["spalten"])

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

    for col_index, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_index, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(
            horizontal="left",
            vertical="center",
        )

    ws.row_dimensions[1].height = 24

    for row_index, artikel in enumerate(artikel_liste, start=2):
        values = build_zeile(artikel, bereich)["werte"]

        for col_index, value in enumerate(values, start=1):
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
            cell.border = Border(bottom=thin_green)

    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(ws.max_row, 1)}"

    widths = []
    for col_index, header in enumerate(headers, start=1):
        max_length = len(str(header))

        for row_index in range(2, ws.max_row + 1):
            value = ws.cell(row=row_index, column=col_index).value
            if value is not None:
                max_length = max(max_length, len(str(value)))

        widths.append(min(max(max_length + 3, 12), 42))

    for col_index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_index)].width = width

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    timestamp = timezone.localtime().strftime("%Y-%m-%d_%H-%M")
    dateiname = f"NOLE_{BEREICHE[bereich]['titel']}_{timestamp}.xlsx"

    response = HttpResponse(
        output.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{dateiname}"'
    )

    return response


@login_required
def artikel_detail(request, artikel_id):
    artikel = get_object_or_404(
        Artikel.objects.select_related("lagerort"),
        pk=artikel_id,
    )

    bereich_key = get_bereich_key(artikel)

    letzte_aktivitaeten = (
        Aktivitaet.objects
        .filter(artikel=artikel)
        .select_related("benutzer")
        .order_by("-erstellt_am", "-pk")[:8]
    )

    return render(
        request,
        "lager/artikel_detail.html",
        {
            "artikel": artikel,
            "bereich_key": bereich_key,
            "bereich_titel": BEREICHE[bereich_key]["titel"],
            "menge_anzeige": format_menge(
                artikel,
                mit_einheit=True,
            ),
            "einheit_anzeige": get_einheit(artikel),
            "letzte_aktivitaeten": letzte_aktivitaeten,
        },
    )


@login_required
def aktivitaeten(request):
    liste = Aktivitaet.objects.all()

    alle = request.user.has_perm("lager.view_all_aktivitaet")

    if not alle:
        liste = liste.filter(benutzer=request.user)

    q = request.GET.get("q", "").strip()
    bereich = request.GET.get("bereich", "")
    aktion = request.GET.get("aktion", "")
    von = request.GET.get("von", "")
    bis = request.GET.get("bis", "")

    if q:
        liste = liste.filter(
            Q(bezeichnung__icontains=q)
            | Q(benutzername__icontains=q)
        )

    if bereich:
        liste = liste.filter(bereich=bereich)

    if aktion:
        liste = liste.filter(aktion=aktion)

    for value, lookup in [
        (von, "erstellt_am__date__gte"),
        (bis, "erstellt_am__date__lte"),
    ]:
        try:
            date = parse_date(value)
        except ValueError:
            date = None

        if date:
            liste = liste.filter(**{lookup: date})

    page = Paginator(liste, 10).get_page(
        request.GET.get("page")
    )

    params = request.GET.copy()
    params.pop("page", None)

    sichtbare_bereiche = (
        (Artikel.Bereich.INNEN, "Lager"),
        (Artikel.Bereich.WERKZEUGE, "Werkzeuge"),
    )

    return render(
        request,
        "lager/aktivitaeten.html",
        {
            "page_obj": page,
            "alle": alle,
            "q": q,
            "gewaehlter_bereich": bereich,
            "aktion": aktion,
            "von": von,
            "bis": bis,
            "filter_query": params.urlencode(),
            "bereiche": sichtbare_bereiche,
            "aktionen": Aktivitaet.Aktion.choices,
        },
    )