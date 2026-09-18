from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook


SHEET_NAME = "Bestand Innen"

EXPECTED_HEADERS = (
    "Bezeichnung",
    "Einheit",
    "Menge",
    "Vorräte/Maschinen",
    "Lagerort",
    "Bezug",
    "Inventarnummer StB",
)


@dataclass(frozen=True)
class BestandInnenZeile:
    excel_zeile: int
    bezeichnung: str
    art: str
    bezug: str
    typ: str
    lagerort: str
    menge: Decimal | None
    einheit: str
    mengenangabe_original: str
    inventarnummer: str
    bestandsstatus: str
    fehler: tuple[str, ...]
    hinweise: tuple[str, ...]


def clean_text(value) -> str:
    if value is None:
        return ""

    return str(value).strip()


def clean_identifier(value) -> str:
    if value is None:
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def parse_decimal(value) -> Decimal | None:
    if value is None:
        return None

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

    return result if result.is_finite() else None

def normalize_einheit(value) -> str | None:
    normalized = clean_text(value).lower().rstrip(".")

    unit_aliases = {
        "st": "stk",
        "stk": "stk",
        "stck": "stk",
        "stück": "stk",
        "stücke": "stk",
        "m": "m",
        "meter": "m",
        "cm": "cm",
        "zentimeter": "cm",
        "m²": "m2",
        "m2": "m2",
        "quadratmeter": "m2",
        "kg": "kg",
        "kilogramm": "kg",
        "l": "liter",
        "liter": "liter",
        "pack": "pack",
        "sack": "sack",
        "säcke": "sack",
        "paar": "paar",
        "kiste": "kiste",
        "karton": "karton",
        "eimer": "eimer",
        "kanister": "kanister",
        "gasflasche": "gasflasche",
        "gasflaschen": "gasflasche",
        "set": "set",
        "pauschal": "pauschal",
    }

    return unit_aliases.get(normalized)


def parse_art(value) -> tuple[str, str | None]:
    normalized = clean_text(value).lower()

    material_values = {
        "vorräte",
        "electric",
        "elektric",
        "möbel",
    }

    werkzeug_values = {
        "werkzeug",
        "maschinen",
        "maschine",
    }

    if normalized in material_values:
        return "material", None

    if normalized in werkzeug_values:
        return "werkzeug", None

    return "", f"Artikelart nicht erkannt: {clean_text(value)}"


def validate_headers(worksheet) -> None:
    actual_headers = tuple(
        worksheet.cell(row=3, column=column).value
        for column in range(1, 8)
    )

    if actual_headers != EXPECTED_HEADERS:
        raise ValueError(
            "Die Spalten von 'Bestand Innen' wurden verändert.\n"
            f"Erwartet: {EXPECTED_HEADERS}\n"
            f"Gefunden: {actual_headers}"
        )


def read_bestand_innen(
    excel_path: str | Path,
) -> list[BestandInnenZeile]:
    workbook = load_workbook(
        filename=excel_path,
        read_only=True,
        data_only=True,
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Arbeitsblatt '{SHEET_NAME}' wurde nicht gefunden"
            )

        worksheet = workbook[SHEET_NAME]

        validate_headers(worksheet)

        imported_rows = []

        for row_number, values in enumerate(
            worksheet.iter_rows(
                min_row=4,
                max_col=7,
                values_only=True,
            ),
            start=4,
        ):
            (
                bezeichnung,
                einheit_raw,
                menge_raw,
                typ_raw,
                lagerort,
                bezug,
                inventarnummer,
            ) = values

            bezeichnung = clean_text(bezeichnung)

            if not bezeichnung:
                continue

            fehler = []
            hinweise = []

            menge = parse_decimal(menge_raw)

            if menge is None:
                fehler.append(
                    f"Menge nicht erkannt: {clean_text(menge_raw)}"
                )

            elif menge < 0:
                fehler.append(
                    "Menge darf nicht negativ sein"
                )

            einheit = normalize_einheit(einheit_raw)

            if einheit is None:
                einheit = "sonstiges"

                fehler.append(
                    f"Einheit nicht erkannt: {clean_text(einheit_raw)}"
                )

            art, art_fehler = parse_art(typ_raw)

            if art_fehler:
                fehler.append(art_fehler)

            lagerort = clean_text(lagerort)

            if not lagerort:
                fehler.append("Lagerort fehlt")

            imported_rows.append(
                BestandInnenZeile(
                    excel_zeile=row_number,
                    bezeichnung=bezeichnung,
                    art=art,
                    bezug=clean_text(bezug),
                    typ=clean_text(typ_raw),
                    lagerort=lagerort,
                    menge=menge,
                    einheit=einheit,
                    mengenangabe_original=clean_text(
                        menge_raw
                    ),
                    inventarnummer=clean_identifier(
                        inventarnummer
                    ),
                    bestandsstatus="vorhanden",
                    fehler=tuple(fehler),
                    hinweise=tuple(hinweise),
                )
            )

        return imported_rows

    finally:
        workbook.close()