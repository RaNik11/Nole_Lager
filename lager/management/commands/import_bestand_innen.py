from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from lager.models import Artikel, Lagerort
from lager.services.importers.bestand_innen import (
    SHEET_NAME,
    read_bestand_innen,
)


class Command(BaseCommand):
    help = "Bestand Innen einmalig aus Excel importieren"

    def add_arguments(self, parser):
        parser.add_argument("excel_path", type=str)

    def handle(self, *args, **options):
        if Artikel.objects.filter(import_quelle=SHEET_NAME).exists():
            raise CommandError(
                "Bestand Innen wurde bereits importiert. "
                "Es wurden keine Daten verändert."
            )

        rows = read_bestand_innen(options["excel_path"])

        if not rows:
            raise CommandError("Keine Artikel gefunden.")

        aktuelle_zeile = None

        try:
            with transaction.atomic():
                for row in rows:
                    aktuelle_zeile = row.excel_zeile

                    lagerort, _ = Lagerort.objects.get_or_create(
                        name=row.lagerort or "Ungeklärt"
                    )

                    # Nur eindeutige Kategorien automatisch zuordnen.
                    # Der originale Kategoriename bleibt in "typ".
                    art = {
                        "vorräte": Artikel.ArtikelArt.MATERIAL,
                        "werkzeug": Artikel.ArtikelArt.WERKZEUG,
                    }.get(
                        row.typ.casefold(),
                        Artikel.ArtikelArt.UNGEKLAERT,
                    )

                    artikel = Artikel(
                        bereich=Artikel.Bereich.INNEN,
                        bezeichnung=row.bezeichnung,
                        art=art,
                        bezug=row.bezug,
                        typ=row.typ,
                        lagerort=lagerort,
                        menge=row.menge,
                        mengenangabe_original=row.mengenangabe_original,
                        einheit=row.einheit,
                        inventarnummer=row.inventarnummer,
                        zustand="",
                        bestandsstatus=Artikel.Bestandsstatus.VORHANDEN,
                        import_quelle=SHEET_NAME,
                        import_zeile=row.excel_zeile,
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
                f"{len(rows)} Artikel in Bestand Innen importiert."
            )
        )