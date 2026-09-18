import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook


SHEET_NAME = "Bestand Aussen"

EXPECTED_HEADERS = (
    "Bezeichnung",
    "Bezug",
    "Lagerort",
    "Typ",
    "Menge",
    "Gerätenr.",
    "Hersteller/Lieferant",
    "funktfähig",
    "defekt",
    "schrott",
)


@dataclass(frozen=True)
class BestandAussenZeile:
    excel_zeile: int
    bezeichnung: str
    bezug: str
    lagerort: str
    typ: str
    menge: Decimal | None
    einheit: str
    mengenangabe_original: str
    geraetenummer: str
    hersteller_lieferant: str
    zustand: str
    fehler: tuple[str, ...]
    hinweise: tuple[str, ...]


def clean_text(value) -> str:
    if value is None:
        return ""

    return str(value).strip()


def parse_decimal(value: str) -> Decimal | None:
    normalized = value.replace(" ", "").replace(",", ".")

    try:
        return Decimal(normalized)
    except InvalidOperation:
        return None


def normalize_einheit(value: str) -> str | None:
    normalized = value.strip().lower().rstrip(".")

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


def parse_menge(
    value,
) -> tuple[Decimal | None, str, str | None]:
    original = clean_text(value)

    if not original:
        return None, "", "Menge fehlt"

    match = re.fullmatch(
        r"(?P<menge>\d+(?:[.,]\d+)?)"
        r"(?:\s*(?P<einheit>[^\d\s].*))?",
        original,
    )

    if match is None:
        return None, "sonstiges", (
            f"Mengenangabe bleibt unverändert: {original}"
        )

    menge = parse_decimal(match.group("menge"))

    if menge is None or not menge.is_finite():
        return None, "sonstiges", (
            f"Menge nicht erkannt: {original}"
        )

    einheit_original = match.group("einheit") or ""

    # Eine reine Zahl wird wie bisher als Stück gelesen.
    if not einheit_original:
        return menge, "stk", None

    einheit = normalize_einheit(einheit_original)

    if einheit is None:
        # Keine Teilmenge aus zusammengesetzten Angaben übernehmen.
        return None, "sonstiges", (
            f"Mengenangabe bleibt unverändert: {original}"
        )

    return menge, einheit, None

def parse_menge_aus_bezug(
    bezug,
) -> tuple[Decimal | None, str]:
    text = clean_text(bezug)

    if not text:
        return None, ""

    # Beispiel:
    # Ø 15 – 5 x 5,80; 1 x 5,20 ... (39,85 m)
    klammern = re.findall(r"\(([^()]*)\)", text)

    for klammer in reversed(klammern):
        match = re.search(
            r"(\d+(?:\s*[.,]\s*\d+)?)\s*m\b",
            klammer,
            flags=re.IGNORECASE,
        )

        if match:
            menge = parse_decimal(match.group(1))

            if menge is not None:
                return menge, "m"

    # Beispiel:
    # Ø 110 x 36 m
    # Ø 18 – 1 x 4,50 m
    match = re.search(
        r"(?:x|×)\s*(\d+(?:[.,]\d+)?)\s*m\.?\s*$",
        text,
        flags=re.IGNORECASE,
    )

    if match:
        menge = parse_decimal(match.group(1))

        if menge is not None:
            return menge, "m"

    return None, ""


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
        return "", None

    if len(gesetzte_zustaende) > 1:
        return "", "Mehrere Zustände sind gleichzeitig gesetzt"

    return gesetzte_zustaende[0], None


def validate_headers(worksheet) -> None:
    actual_headers = tuple(
        worksheet.cell(row=2, column=column).value
        for column in range(1, 11)
    )

    if actual_headers != EXPECTED_HEADERS:
        raise ValueError(
            "Die Spalten von 'Bestand Aussen' wurden verändert.\n"
            f"Erwartet: {EXPECTED_HEADERS}\n"
            f"Gefunden: {actual_headers}"
        )


def read_bestand_aussen(
    excel_path: str | Path,
) -> list[BestandAussenZeile]:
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
                min_row=3,
                max_col=10,
                values_only=True,
            ),
            start=3,
        ):
            (
                bezeichnung,
                bezug,
                lagerort,
                typ,
                menge_raw,
                geraetenummer,
                hersteller_lieferant,
                funktionsfaehig,
                defekt,
                schrott,
            ) = values

            bezeichnung = clean_text(bezeichnung)

            if not bezeichnung:
                continue

            bezug = clean_text(bezug)
            fehler = []
            hinweise = []

            menge, einheit, menge_fehler = parse_menge(
                menge_raw
            )

            if menge_fehler:
                fehler.append(menge_fehler)

            zustand, zustand_fehler = parse_zustand(
                funktionsfaehig,
                defekt,
                schrott,
            )

            if zustand_fehler:
                fehler.append(zustand_fehler)

            imported_rows.append(
                BestandAussenZeile(
                    excel_zeile=row_number,
                    bezeichnung=bezeichnung,
                    bezug=bezug,
                    lagerort=clean_text(lagerort)
                    or "Lager Außen",
                    typ=clean_text(typ),
                    menge=menge,
                    einheit=einheit,
                    mengenangabe_original=clean_text(
                        menge_raw
                    ),
                    geraetenummer=clean_text(
                        geraetenummer
                    ),
                    hersteller_lieferant=clean_text(
                        hersteller_lieferant
                    ),
                    zustand=zustand,
                    fehler=tuple(fehler),
                    hinweise=tuple(hinweise),
                )
            )

        return imported_rows

    finally:
        workbook.close()