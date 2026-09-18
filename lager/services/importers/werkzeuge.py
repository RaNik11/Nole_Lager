from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook


SHEET_NAME = "Werkzeuge"

EXPECTED_HEADERS = (
    "Bezeichnung",
    "Bezug",
    "Lagerort",
    "Typ",
    "Menge",
    "Inventarnummer",
    "Serien-/Gäretennummer",
    "Hersteller / Lieferant",
    "Funk.-fähig",
    "Defekt",
    "Schrott",
)


@dataclass(frozen=True)
class WerkzeugZeile:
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
    geraetenummer: str
    hersteller_lieferant: str
    zustand: str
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


def validate_headers(worksheet) -> None:
    actual_headers = tuple(
        clean_text(
            worksheet.cell(row=2, column=column).value
        )
        for column in range(1, 12)
    )

    if actual_headers != EXPECTED_HEADERS:
        raise ValueError(
            "Die Spalten von 'Werkzeuge' wurden verändert.\n"
            f"Erwartet: {EXPECTED_HEADERS}\n"
            f"Gefunden: {actual_headers}"
        )


def read_werkzeuge(
    excel_path: str | Path,
) -> list[WerkzeugZeile]:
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
                max_col=11,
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
                inventarnummer,
                geraetenummer,
                hersteller_lieferant,
                funktionsfaehig,
                defekt,
                schrott,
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

            lagerort = clean_text(lagerort)

            if not lagerort:
                fehler.append("Lagerort fehlt")

            zustand, zustand_problem = parse_zustand(
                funktionsfaehig,
                defekt,
                schrott,
            )

            if zustand_problem == "Zustand fehlt":
                hinweise.append(zustand_problem)

            elif zustand_problem:
                fehler.append(zustand_problem)

            imported_rows.append(
                WerkzeugZeile(
                    excel_zeile=row_number,
                    bezeichnung=bezeichnung,
                    art="werkzeug",
                    bezug=clean_text(bezug),
                    typ=clean_text(typ),
                    lagerort=lagerort,
                    menge=menge,
                    einheit="stk",
                    mengenangabe_original=clean_text(
                        menge_raw
                    ),
                    inventarnummer=clean_identifier(
                        inventarnummer
                    ),
                    geraetenummer=clean_identifier(
                        geraetenummer
                    ),
                    hersteller_lieferant=clean_text(
                        hersteller_lieferant
                    ),
                    zustand=zustand,
                    bestandsstatus="vorhanden",
                    fehler=tuple(fehler),
                    hinweise=tuple(hinweise),
                )
            )

        return imported_rows

    finally:
        workbook.close()