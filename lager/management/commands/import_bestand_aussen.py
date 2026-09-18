from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from lager.models import Artikel, Lagerort
from lager.services.importers.bestand_aussen import (
    SHEET_NAME,
    clean_text,
    read_bestand_aussen,
)


class Command(BaseCommand):
    help = "Bestand Aussen einmalig aus Excel importieren"

    def add_arguments(self, parser):
        parser.add_argument("excel_path", type=str)

    def handle(self, *args, **options):
        quelle = SHEET_NAME

        if Artikel.objects.filter(import_quelle=quelle).exists():
            raise CommandError(
                "Bestand Aussen wurde bereits importiert. "
                "Es wurden keine Daten verändert."
            )

        rows = read_bestand_aussen(options["excel_path"])

        if not rows:
            raise CommandError("Keine Artikel gefunden.")

        # Originale Zustandsmarkierungen zusätzlich erhalten:
        # Auch widersprüchliche Markierungen dürfen nicht verloren gehen.
        workbook = load_workbook(
            options["excel_path"],
            read_only=True,
            data_only=True,
        )

        try:
            worksheet = workbook[SHEET_NAME]
            original_zustaende = {
                nummer: values[7:10]
                for nummer, values in enumerate(
                    worksheet.iter_rows(
                        min_row=3,
                        max_col=10,
                        values_only=True,
                    ),
                    start=3,
                )
            }
        finally:
            workbook.close()

        aktuelle_zeile = None

        try:
            with transaction.atomic():
                for row in rows:
                    aktuelle_zeile = row.excel_zeile

                    lagerort, _ = Lagerort.objects.get_or_create(
                        name=row.lagerort
                    )

                    markierungen = original_zustaende[row.excel_zeile]
                    zustand_original = "\n".join(
                        f"{name}: {clean_text(value)}"
                        for name, value in zip(
                            ("funktfähig", "defekt", "schrott"),
                            markierungen,
                        )
                        if clean_text(value)
                    )

                    artikel = Artikel(
                        bereich=Artikel.Bereich.AUSSEN,
                        bezeichnung=row.bezeichnung,
                        art=Artikel.ArtikelArt.UNGEKLAERT,
                        bezug=row.bezug,
                        typ=row.typ,
                        lagerort=lagerort,
                        menge=row.menge,
                        mengenangabe_original=row.mengenangabe_original,
                        einheit=row.einheit or Artikel.Einheit.SONSTIGES,
                        geraetenummer=row.geraetenummer,
                        hersteller_lieferant=row.hersteller_lieferant,
                        zustand=row.zustand,
                        bestandsstatus=Artikel.Bestandsstatus.VORHANDEN,
                        import_quelle=quelle,
                        import_zeile=row.excel_zeile,
                        notiz=(
                            f"Zustandsmarkierungen aus Excel:\n"
                            f"{zustand_original}"
                            if zustand_original
                            else ""
                        ),
                    )

                    artikel.full_clean()
                    artikel.save()

        except ValidationError as exc:
            raise CommandError(
                f"Excel-Zeile {aktuelle_zeile}: {exc}\n"
                "Der gesamte Import wurde zurückgerollt."
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(rows)} Artikel in Bestand Aussen importiert."
            )
        )

