from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook


GERAETE_SHEET = "Geräte"
GOEPPINGEN_SHEET = "Göppingen"

GERAETE_HEADER_ROW = 1
GOEPPINGEN_HEADER_ROW = 4


GERAETE_EXPECTED_HEADERS = (
    "Gerätebezeichnung",
    "Bezug",
    "Lagerort",
    "Typ",
    "Menge",
    "Inventarnummer",
    "Serien-/Gerätenummer",
    "Hersteller / Lieferant",
    "funkt.- fähig",
    "defekt",
    "schrott",
)


GOEPPINGEN_EXPECTED_HEADERS = (
    "Bezeichnung",
    "Einheit",
    "Stück",
    "EK",
    "Summe",
    "Inventarnummer StB",
    "Vorräte/Maschinen",
    "Lagerort",
    "Bezug",
    "Jahr",
    "Änderung",
)


@dataclass(frozen=True)
class NeuerBestandZeile:
    quelle: str
    excel_zeile: int

    bereich: str

    bezeichnung: str
    art: str
    bezug: str
    typ: str

    lagerort: str

    menge: Decimal | None
    einheit: str
    mengenangabe_original: str

    inventarnummer: str
    geraetenummer: str
    hersteller_lieferant: str

    zustand: str
    bestandsstatus: str

    fehler: tuple[str, ...]
    hinweise: tuple[str, ...]


# ---------------------------------------------------------
# Allgemeine Hilfsfunktionen
# ---------------------------------------------------------

def clean_text(value) -> str:
    if value is None:
        return ""

    return str(value).strip()


def clean_limited_text(
    value,
    max_length: int,
    field_name: str,
) -> tuple[str, str | None]:
    """
    Bereinigt Text und kürzt ihn sicher auf die maximale Länge
    des entsprechenden Django-Model-Feldes.

    Die Kürzung wird nicht als Fehler behandelt, sondern als Hinweis.
    """
    text = clean_text(value)

    if len(text) <= max_length:
        return text, None

    return (
        text[:max_length],
        (
            f"{field_name} wurde von {len(text)} "
            f"auf {max_length} Zeichen gekürzt"
        ),
    )


def clean_identifier(value) -> str:
    """
    Verhindert z. B.:

        2086.0

    und erzeugt stattdessen:

        2086
    """
    if value is None:
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def clean_header(value) -> str:
    """
    Excel-Überschriften können Zeilenumbrüche enthalten.

    Aus:

        funkt.-
        fähig

    wird:

        funkt.- fähig
    """
    return " ".join(clean_text(value).split())


def parse_decimal(value) -> Decimal | None:
    if value is None:
        return None

    if isinstance(value, Decimal):
        result = value

    elif isinstance(value, (int, float)):
        try:
            result = Decimal(str(value))

        except InvalidOperation:
            return None

    else:
        normalized = (
            str(value)
            .strip()
            .replace(" ", "")
            .replace(",", ".")
        )

        if not normalized:
            return None

        try:
            result = Decimal(normalized)

        except InvalidOperation:
            return None

    if not result.is_finite():
        return None

    return result


def add_length_hint(
    hinweise: list[str],
    problem: str | None,
) -> None:
    if problem:
        hinweise.append(problem)


# ---------------------------------------------------------
# Einheit
# ---------------------------------------------------------

def normalize_einheit(value) -> str | None:
    normalized = clean_text(value).casefold().rstrip(".")

    if not normalized:
        return None

    aliases = {
        # Stück
        "st": "stk",
        "stk": "stk",
        "stck": "stk",
        "stück": "stk",
        "stücke": "stk",

        # Länge
        "m": "m",
        "meter": "m",

        "cm": "cm",
        "zentimeter": "cm",

        # Fläche
        "m²": "m2",
        "m2": "m2",
        "quadratmeter": "m2",

        # Gewicht
        "kg": "kg",
        "kilogramm": "kg",

        # Flüssigkeit
        "l": "liter",
        "ltr": "liter",
        "liter": "liter",

        # Verpackung
        "pack": "pack",
        "pck": "pack",

        "sack": "sack",
        "säcke": "sack",

        "paar": "paar",
        "kiste": "kiste",
        "karton": "karton",
        "eimer": "eimer",
        "kanister": "kanister",

        # Sonstiges
        "gasflasche": "gasflasche",
        "gasflaschen": "gasflasche",

        "set": "set",
        "pauschal": "pauschal",
    }

    return aliases.get(normalized)


# ---------------------------------------------------------
# Zustand Geräte
# ---------------------------------------------------------

def parse_zustand(
    funktionsfaehig,
    defekt,
    schrott,
) -> tuple[str, str | None]:
    gesetzte_zustaende = []

    if clean_text(funktionsfaehig):
        gesetzte_zustaende.append("funktionsfaehig")

    if clean_text(defekt):
        gesetzte_zustaende.append("defekt")

    if clean_text(schrott):
        gesetzte_zustaende.append("schrott")

    if not gesetzte_zustaende:
        return "", "Zustand fehlt"

    if len(gesetzte_zustaende) > 1:
        return "", "Mehrere Zustände sind gleichzeitig gesetzt"

    return gesetzte_zustaende[0], None


# ---------------------------------------------------------
# Artikelart Göppingen
# ---------------------------------------------------------

def parse_art(value) -> tuple[str, str | None]:
    normalized = clean_text(value).casefold()

    if normalized == "vorräte":
        return "material", None

    if normalized in {
        "werkzeug",
        "maschine",
        "maschinen",
    }:
        return "werkzeug", None

    if not normalized:
        return "ungeklaert", "Artikelart fehlt"

    return (
        "ungeklaert",
        f"Artikelart nicht erkannt: {clean_text(value)}",
    )


# ---------------------------------------------------------
# Header prüfen
# ---------------------------------------------------------

def validate_geraete_headers(worksheet) -> None:
    actual_headers = tuple(
        clean_header(
            worksheet.cell(
                row=GERAETE_HEADER_ROW,
                column=column,
            ).value
        )
        for column in range(1, 12)
    )

    expected_headers = tuple(
        clean_header(value)
        for value in GERAETE_EXPECTED_HEADERS
    )

    if actual_headers != expected_headers:
        raise ValueError(
            "Die Spalten von 'Geräte' wurden verändert.\n"
            f"Erwartet: {expected_headers}\n"
            f"Gefunden: {actual_headers}"
        )


def validate_goeppingen_headers(worksheet) -> None:
    actual_headers = tuple(
        clean_header(
            worksheet.cell(
                row=GOEPPINGEN_HEADER_ROW,
                column=column,
            ).value
        )
        for column in range(1, 12)
    )

    expected_headers = tuple(
        clean_header(value)
        for value in GOEPPINGEN_EXPECTED_HEADERS
    )

    if actual_headers != expected_headers:
        raise ValueError(
            "Die Spalten von 'Göppingen' wurden verändert.\n"
            f"Erwartet: {expected_headers}\n"
            f"Gefunden: {actual_headers}"
        )


# ---------------------------------------------------------
# Geräte
# ---------------------------------------------------------

def read_geraete(
    workbook,
) -> list[NeuerBestandZeile]:
    if GERAETE_SHEET not in workbook.sheetnames:
        raise ValueError(
            f"Arbeitsblatt '{GERAETE_SHEET}' wurde nicht gefunden"
        )

    worksheet = workbook[GERAETE_SHEET]

    validate_geraete_headers(worksheet)

    imported_rows = []

    for row_number, values in enumerate(
        worksheet.iter_rows(
            min_row=GERAETE_HEADER_ROW + 1,
            max_col=11,
            values_only=True,
        ),
        start=GERAETE_HEADER_ROW + 1,
    ):
        (
            bezeichnung_raw,
            bezug_raw,
            lagerort_raw,
            typ_raw,
            menge_raw,
            inventarnummer_raw,
            geraetenummer_raw,
            hersteller_lieferant_raw,
            funktionsfaehig,
            defekt,
            schrott,
        ) = values

        bezeichnung_original = clean_text(bezeichnung_raw)

        # Leere Excel-Zeilen ignorieren
        if not bezeichnung_original:
            continue

        fehler = []
        hinweise = []

        # -------------------------
        # Textfelder sicher kürzen
        # -------------------------

        bezeichnung, problem = clean_limited_text(
            bezeichnung_original,
            255,
            "Bezeichnung",
        )
        add_length_hint(hinweise, problem)

        bezug, problem = clean_limited_text(
            bezug_raw,
            150,
            "Bezug",
        )
        add_length_hint(hinweise, problem)

        typ, problem = clean_limited_text(
            typ_raw,
            150,
            "Typ",
        )
        add_length_hint(hinweise, problem)

        lagerort, problem = clean_limited_text(
            lagerort_raw,
            100,
            "Lagerort",
        )
        add_length_hint(hinweise, problem)

        inventarnummer, problem = clean_limited_text(
            clean_identifier(inventarnummer_raw),
            100,
            "Inventarnummer",
        )
        add_length_hint(hinweise, problem)

        geraetenummer, problem = clean_limited_text(
            clean_identifier(geraetenummer_raw),
            150,
            "Serien-/Gerätenummer",
        )
        add_length_hint(hinweise, problem)

        hersteller_lieferant, problem = clean_limited_text(
            hersteller_lieferant_raw,
            200,
            "Hersteller/Lieferant",
        )
        add_length_hint(hinweise, problem)

        mengenangabe_original, problem = clean_limited_text(
            menge_raw,
            150,
            "Ursprüngliche Mengenangabe",
        )
        add_length_hint(hinweise, problem)

        # -------------------------
        # Menge
        # -------------------------

        menge = parse_decimal(menge_raw)

        if menge is None:
            if clean_text(menge_raw):
                fehler.append(
                    f"Menge nicht erkannt: "
                    f"{clean_text(menge_raw)}"
                )

            else:
                hinweise.append(
                    "Menge fehlt"
                )

        elif menge < 0:
            fehler.append(
                "Menge darf nicht negativ sein"
            )

        # -------------------------
        # Lagerort
        # -------------------------

        if not lagerort:
            lagerort = "Ungeklärt"

            hinweise.append(
                "Lagerort fehlt; "
                "'Ungeklärt' wird verwendet"
            )

        # -------------------------
        # Zustand
        # -------------------------

        zustand, zustand_problem = parse_zustand(
            funktionsfaehig,
            defekt,
            schrott,
        )

        if zustand_problem == "Zustand fehlt":
            hinweise.append(
                zustand_problem
            )

        elif zustand_problem:
            fehler.append(
                zustand_problem
            )

        # -------------------------
        # Datensatz
        # -------------------------

        imported_rows.append(
            NeuerBestandZeile(
                quelle=GERAETE_SHEET,
                excel_zeile=row_number,

                bereich="werkzeuge",

                bezeichnung=bezeichnung,
                art="werkzeug",

                bezug=bezug,
                typ=typ,

                lagerort=lagerort,

                menge=menge,
                einheit="stk",

                mengenangabe_original=mengenangabe_original,

                inventarnummer=inventarnummer,
                geraetenummer=geraetenummer,
                hersteller_lieferant=hersteller_lieferant,

                zustand=zustand,

                bestandsstatus="vorhanden",

                fehler=tuple(fehler),
                hinweise=tuple(hinweise),
            )
        )

    return imported_rows


# ---------------------------------------------------------
# Göppingen
# ---------------------------------------------------------

def read_goeppingen(
    workbook,
) -> list[NeuerBestandZeile]:
    if GOEPPINGEN_SHEET not in workbook.sheetnames:
        raise ValueError(
            f"Arbeitsblatt '{GOEPPINGEN_SHEET}' "
            f"wurde nicht gefunden"
        )

    worksheet = workbook[GOEPPINGEN_SHEET]

    validate_goeppingen_headers(worksheet)

    imported_rows = []

    for row_number, values in enumerate(
        worksheet.iter_rows(
            min_row=GOEPPINGEN_HEADER_ROW + 1,
            max_col=11,
            values_only=True,
        ),
        start=GOEPPINGEN_HEADER_ROW + 1,
    ):
        (
            bezeichnung_raw,
            einheit_raw,
            menge_raw,

            # Bewusst nicht importiert
            _ek,
            _summe,

            inventarnummer_raw,
            typ_raw,
            lagerort_raw,
            bezug_raw,

            # Bewusst nicht importiert
            _jahr,
            _aenderung,
        ) = values

        bezeichnung_original = clean_text(bezeichnung_raw)

        if not bezeichnung_original:
            continue

        fehler = []
        hinweise = []

        # -------------------------
        # Textfelder sicher kürzen
        # -------------------------

        bezeichnung, problem = clean_limited_text(
            bezeichnung_original,
            255,
            "Bezeichnung",
        )
        add_length_hint(hinweise, problem)

        bezug, problem = clean_limited_text(
            bezug_raw,
            150,
            "Bezug",
        )
        add_length_hint(hinweise, problem)

        typ, problem = clean_limited_text(
            typ_raw,
            150,
            "Typ",
        )
        add_length_hint(hinweise, problem)

        lagerort, problem = clean_limited_text(
            lagerort_raw,
            100,
            "Lagerort",
        )
        add_length_hint(hinweise, problem)

        inventarnummer, problem = clean_limited_text(
            clean_identifier(inventarnummer_raw),
            100,
            "Inventarnummer",
        )
        add_length_hint(hinweise, problem)

        mengenangabe_original, problem = clean_limited_text(
            menge_raw,
            150,
            "Ursprüngliche Mengenangabe",
        )
        add_length_hint(hinweise, problem)

        # -------------------------
        # Menge
        # -------------------------

        menge = parse_decimal(menge_raw)

        if menge is None:
            if clean_text(menge_raw):
                fehler.append(
                    f"Menge nicht erkannt: "
                    f"{clean_text(menge_raw)}"
                )

            else:
                hinweise.append(
                    "Menge fehlt"
                )

        elif menge < 0:
            fehler.append(
                "Menge darf nicht negativ sein"
            )

        # -------------------------
        # Einheit
        # -------------------------

        einheit = normalize_einheit(
            einheit_raw
        )

        if einheit is None:
            if clean_text(einheit_raw):
                einheit = "sonstiges"

                fehler.append(
                    f"Einheit nicht erkannt: "
                    f"{clean_text(einheit_raw)}"
                )

            else:
                einheit = "sonstiges"

                hinweise.append(
                    "Einheit fehlt; "
                    "'Sonstiges' wird verwendet"
                )

        # -------------------------
        # Artikelart
        # -------------------------

        art, art_problem = parse_art(
            typ_raw
        )

        if art_problem:
            hinweise.append(
                art_problem
            )

        # -------------------------
        # Lagerort
        # -------------------------

        if not lagerort:
            lagerort = "Ungeklärt"

            hinweise.append(
                "Lagerort fehlt; "
                "'Ungeklärt' wird verwendet"
            )

        # -------------------------
        # Datensatz
        # -------------------------

        imported_rows.append(
            NeuerBestandZeile(
                quelle=GOEPPINGEN_SHEET,
                excel_zeile=row_number,

                bereich="innen",

                bezeichnung=bezeichnung,
                art=art,

                bezug=bezug,
                typ=typ,

                lagerort=lagerort,

                menge=menge,
                einheit=einheit,

                mengenangabe_original=mengenangabe_original,

                inventarnummer=inventarnummer,

                geraetenummer="",
                hersteller_lieferant="",

                zustand="",

                bestandsstatus="vorhanden",

                fehler=tuple(fehler),
                hinweise=tuple(hinweise),
            )
        )

    return imported_rows


# ---------------------------------------------------------
# Gesamten neuen Bestand lesen
# ---------------------------------------------------------

def read_neuer_bestand(
    excel_path: str | Path,
) -> list[NeuerBestandZeile]:
    workbook = load_workbook(
        filename=excel_path,
        read_only=True,
        data_only=True,
    )

    try:
        rows = []

        rows.extend(
            read_geraete(workbook)
        )

        rows.extend(
            read_goeppingen(workbook)
        )

        # "Weilimdorf" wird absichtlich NICHT gelesen.

        return rows

    finally:
        workbook.close()
        