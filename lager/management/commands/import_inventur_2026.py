from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from lager.models import (
    Aktivitaet,
    Artikel,
    Geraet,
    Lagerbewegung,
    Lagerort,
)


GOEPPINGEN_SHEET = "Göppingen"
GERAETE_SHEET = "Geräte"

GOEPPINGEN_HEADER_ROW = 4
GERAETE_HEADER_ROW = 1

IMPORT_QUELLE_GOEPPINGEN = "Inventur 2026 - Göppingen"
IMPORT_QUELLE_GERAETE = "Inventur 2026 - Geräte"


def clean_text(value) -> str:
    if value is None:
        return ""

    return str(value).strip()


def parse_decimal(value):
    if value is None:
        return None

    if isinstance(value, Decimal):
        return value

    if isinstance(value, (int, float)):
        return Decimal(str(value))

    text = (
        str(value)
        .strip()
        .replace("€", "")
        .replace(" ", "")
    )

    if not text:
        return None

    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")

    else:
        text = text.replace(",", ".")

    try:
        value = Decimal(text)

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):
        return None

    if not value.is_finite():
        return None

    return value


def parse_jahr(value):
    if value is None:
        return None

    try:
        jahr = int(value)

    except (
        TypeError,
        ValueError,
    ):
        return None

    if jahr < 1900 or jahr > 2100:
        return None

    return jahr


def parse_zustand(
    funktionsfaehig,
    defekt,
    schrott,
):
    funktionsfaehig = clean_text(
        funktionsfaehig
    )

    defekt = clean_text(
        defekt
    )

    schrott = clean_text(
        schrott
    )

    if schrott == "+":
        return Geraet.Zustand.SCHROTT

    if defekt == "+":
        return Geraet.Zustand.DEFEKT

    if funktionsfaehig == "+":
        return Geraet.Zustand.FUNKTIONSFAEHIG

    return Geraet.Zustand.UNBEKANNT


def get_lagerort(value):
    name = clean_text(value)

    if not name:
        return None

    lagerort, _created = (
        Lagerort.objects.get_or_create(
            name=name
        )
    )

    return lagerort


class Command(BaseCommand):
    help = (
        "Importiert die Inventur 2026 "
        "aus den Tabellenblättern "
        "'Göppingen' und 'Geräte'."
    )

    def add_arguments(
        self,
        parser,
    ):
        parser.add_argument(
            "datei",
            type=str,
            help="Pfad zur Inventur-XLSX-Datei",
        )

        parser.add_argument(
            "--reset",
            action="store_true",
            help=(
                "Löscht vor dem Import alle "
                "Artikel, Geräte und Lagerorte."
            ),
        )

    def handle(
        self,
        *args,
        **options,
    ):
        datei = Path(
            options["datei"]
        )

        if not datei.exists():
            raise CommandError(
                f"Datei nicht gefunden: {datei}"
            )

        self.stdout.write(
            f"Importiere: {datei}"
        )

        try:
            workbook = load_workbook(
                filename=datei,
                data_only=True,
                read_only=True,
            )

        except Exception as exc:
            raise CommandError(
                f"Excel-Datei konnte nicht "
                f"geöffnet werden: {exc}"
            ) from exc

        for sheet_name in (
            GOEPPINGEN_SHEET,
            GERAETE_SHEET,
        ):
            if sheet_name not in workbook.sheetnames:
                raise CommandError(
                    f"Tabellenblatt fehlt: "
                    f"{sheet_name}"
                )

        with transaction.atomic():
            if options["reset"]:
                self._reset_inventory()

            artikel_count = (
                self._import_goeppingen(
                    workbook[GOEPPINGEN_SHEET]
                )
            )

            geraete_count = (
                self._import_geraete(
                    workbook[GERAETE_SHEET]
                )
            )

        workbook.close()

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                "Import erfolgreich."
            )
        )

        self.stdout.write(
            f"Göppingen: {artikel_count} "
            f"Artikel importiert."
        )

        self.stdout.write(
            f"Geräte: {geraete_count} "
            f"Geräte importiert."
        )

        self.stdout.write(
            f"Lagerorte: "
            f"{Lagerort.objects.count()}"
        )

    def _reset_inventory(self):
        self.stdout.write(
            "Alte Inventurdaten werden gelöscht ..."
        )

        Aktivitaet.objects.filter(
            artikel__isnull=False
        ).delete()

        Aktivitaet.objects.filter(
            geraet__isnull=False
        ).delete()

        Lagerbewegung.objects.all().delete()

        Artikel.objects.all().delete()
        Geraet.objects.all().delete()

        Lagerort.objects.all().delete()

    def _import_goeppingen(
        self,
        worksheet,
    ):
        count = 0

        for excel_row, values in enumerate(
            worksheet.iter_rows(
                min_row=(
                    GOEPPINGEN_HEADER_ROW
                    + 1
                ),
                max_col=9,
                values_only=True,
            ),
            start=(
                GOEPPINGEN_HEADER_ROW
                + 1
            ),
        ):
            (
                bezeichnung,
                einheit,
                stueck,
                _ek,
                _summe,
                _inventarnummer,
                gruppe,
                lagerort_raw,
                bezug,
            ) = values

            bezeichnung = clean_text(
                bezeichnung
            )

            if not bezeichnung:
                continue

            menge = parse_decimal(
                stueck
            )

            lagerort = get_lagerort(
                lagerort_raw
            )

            Artikel.objects.update_or_create(
                import_quelle=(
                    IMPORT_QUELLE_GOEPPINGEN
                ),
                import_zeile=excel_row,
                defaults={
                    "bezeichnung": bezeichnung,
                    "einheit": clean_text(
                        einheit
                    ),
                    "menge": menge,
                    "gruppe": clean_text(
                        gruppe
                    ),
                    "lagerort": lagerort,
                    "bezug": clean_text(
                        bezug
                    ),
                },
            )

            count += 1

        return count

    def _import_geraete(
        self,
        worksheet,
    ):
        count = 0

        for excel_row, values in enumerate(
            worksheet.iter_rows(
                min_row=(
                    GERAETE_HEADER_ROW
                    + 1
                ),
                max_col=15,
                values_only=True,
            ),
            start=(
                GERAETE_HEADER_ROW
                + 1
            ),
        ):
            (
                bezeichnung,
                bezug,
                lagerort_raw,
                typ,
                menge_raw,
                inventarnummer,
                seriennummer,
                hersteller_lieferant,
                funktionsfaehig,
                defekt,
                schrott,
                ek_raw,
                summe_raw,
                division,
                jahr_raw,
            ) = values

            bezeichnung = clean_text(
                bezeichnung
            )

            # Überspringt unter anderem
            # die Summenzeile am Tabellenende.
            if not bezeichnung:
                continue

            lagerort = get_lagerort(
                lagerort_raw
            )

            zustand = parse_zustand(
                funktionsfaehig,
                defekt,
                schrott,
            )

            Geraet.objects.update_or_create(
                import_quelle=(
                    IMPORT_QUELLE_GERAETE
                ),
                import_zeile=excel_row,
                defaults={
                    "bezeichnung": bezeichnung,
                    "bezug": clean_text(
                        bezug
                    ),
                    "lagerort": lagerort,
                    "typ": clean_text(
                        typ
                    ),
                    "menge": parse_decimal(
                        menge_raw
                    ),
                    "inventarnummer": clean_text(
                        inventarnummer
                    ),
                    "seriennummer": clean_text(
                        seriennummer
                    ),
                    "hersteller_lieferant": (
                        clean_text(
                            hersteller_lieferant
                        )
                    ),
                    "zustand": zustand,
                    "ek": parse_decimal(
                        ek_raw
                    ),
                    "summe": parse_decimal(
                        summe_raw
                    ),
                    "division": clean_text(
                        division
                    ),
                    "jahr": parse_jahr(
                        jahr_raw
                    ),
                },
            )

            count += 1

        return count
    