from pathlib import Path

from openpyxl import load_workbook

from .bestand_innen import (
    BestandInnenZeile,
    EXPECTED_HEADERS,
    clean_identifier,
    clean_text,
    normalize_einheit,
    parse_decimal,
)


SHEET_NAME = "Fehlende"


def read_fehlende(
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
                f"Arbeitsblatt '{SHEET_NAME}' wurde nicht gefunden."
            )

        worksheet = workbook[SHEET_NAME]

        actual_headers = tuple(
            clean_text(worksheet.cell(row=2, column=column).value)
            for column in range(1, 8)
        )

        if actual_headers != EXPECTED_HEADERS:
            raise ValueError(
                "Die Spalten von 'Fehlende' wurden verändert.\n"
                f"Erwartet: {EXPECTED_HEADERS}\n"
                f"Gefunden: {actual_headers}"
            )

        rows = []

        for row_number, values in enumerate(
            worksheet.iter_rows(
                min_row=3,
                max_col=7,
                values_only=True,
            ),
            start=3,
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
            menge = parse_decimal(menge_raw)
            einheit = normalize_einheit(einheit_raw)
            typ = clean_text(typ_raw)
            lagerort = clean_text(lagerort)

            if menge is None:
                fehler.append(
                    f"Menge nicht erkannt: {clean_text(menge_raw)}"
                )
            elif menge < 0:
                fehler.append("Menge darf nicht negativ sein")

            if einheit is None:
                einheit = "sonstiges"
                fehler.append(
                    f"Einheit nicht erkannt: {clean_text(einheit_raw)}"
                )

            if not lagerort:
                fehler.append("Lagerort fehlt")

            art = {
                "vorräte": "material",
                "werkzeug": "werkzeug",
            }.get(typ.casefold(), "ungeklaert")

            rows.append(
                BestandInnenZeile(
                    excel_zeile=row_number,
                    bezeichnung=bezeichnung,
                    art=art,
                    bezug=clean_text(bezug),
                    typ=typ,
                    lagerort=lagerort,
                    menge=menge,
                    einheit=einheit,
                    mengenangabe_original=clean_text(menge_raw),
                    inventarnummer=clean_identifier(inventarnummer),
                    bestandsstatus="fehlend",
                    fehler=tuple(fehler),
                    hinweise=(),
                )
            )

        return rows

    finally:
        workbook.close()