from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from lager.models import Artikel, Lagerort
from lager.services.importers.neuer_bestand import read_neuer_bestand


class Command(BaseCommand):
    help = (
        "Importiert den neuen Lagerbestand aus den Arbeitsblättern "
        "'Geräte' und 'Göppingen'. "
        "'Weilimdorf' wird ignoriert."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "excel_path",
            type=str,
            help="Pfad zur Excel-Datei",
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=(
                "Prüft die Excel-Datei und zeigt Fehler/Hinweise an, "
                "ohne Daten zu speichern."
            ),
        )

        parser.add_argument(
            "--replace",
            action="store_true",
            help=(
                "Ersetzt den bestehenden Lagerbestand durch die "
                "Daten aus 'Geräte' und 'Göppingen'."
            ),
        )

    def handle(self, *args, **options):
        excel_path = options["excel_path"]
        dry_run = options["dry_run"]
        replace = options["replace"]

        if dry_run and replace:
            raise CommandError(
                "--dry-run und --replace dürfen nicht gleichzeitig verwendet werden."
            )

        # ---------------------------------------------------------
        # Excel lesen
        # ---------------------------------------------------------

        try:
            rows = read_neuer_bestand(excel_path)

        except FileNotFoundError as exc:
            raise CommandError(
                f"Excel-Datei wurde nicht gefunden: {excel_path}"
            ) from exc

        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        if not rows:
            raise CommandError(
                "Es wurden keine importierbaren Artikel gefunden."
            )

        # ---------------------------------------------------------
        # Fehler / Hinweise sammeln
        # ---------------------------------------------------------

        fehler_liste = []
        hinweise_liste = []

        for row in rows:
            for fehler in row.fehler:
                fehler_liste.append(
                    (
                        row.quelle,
                        row.excel_zeile,
                        row.bezeichnung,
                        fehler,
                    )
                )

            for hinweis in row.hinweise:
                hinweise_liste.append(
                    (
                        row.quelle,
                        row.excel_zeile,
                        row.bezeichnung,
                        hinweis,
                    )
                )

        # ---------------------------------------------------------
        # Zusammenfassung
        # ---------------------------------------------------------

        geraete_count = sum(
            1
            for row in rows
            if row.quelle == "Geräte"
        )

        goeppingen_count = sum(
            1
            for row in rows
            if row.quelle == "Göppingen"
        )

        self.stdout.write("")
        self.stdout.write(
            self.style.MIGRATE_HEADING(
                "Neuer Lagerbestand"
            )
        )

        self.stdout.write(
            f"Geräte:      {geraete_count}"
        )

        self.stdout.write(
            f"Göppingen:   {goeppingen_count}"
        )

        self.stdout.write(
            f"Gesamt:      {len(rows)}"
        )

        self.stdout.write(
            f"Fehler:      {len(fehler_liste)}"
        )

        self.stdout.write(
            f"Hinweise:    {len(hinweise_liste)}"
        )

        self.stdout.write("")

        # ---------------------------------------------------------
        # Fehler ausgeben
        # ---------------------------------------------------------

        if fehler_liste:
            self.stdout.write(
                self.style.ERROR(
                    "Fehler:"
                )
            )

            for (
                quelle,
                excel_zeile,
                bezeichnung,
                fehler,
            ) in fehler_liste:
                self.stdout.write(
                    self.style.ERROR(
                        f"- {quelle}, Zeile {excel_zeile}, "
                        f"{bezeichnung}: {fehler}"
                    )
                )

            self.stdout.write("")

        # ---------------------------------------------------------
        # Hinweise ausgeben
        # ---------------------------------------------------------

        if hinweise_liste:
            self.stdout.write(
                self.style.WARNING(
                    "Hinweise:"
                )
            )

            for (
                quelle,
                excel_zeile,
                bezeichnung,
                hinweis,
            ) in hinweise_liste:
                self.stdout.write(
                    self.style.WARNING(
                        f"- {quelle}, Zeile {excel_zeile}, "
                        f"{bezeichnung}: {hinweis}"
                    )
                )

            self.stdout.write("")

        # ---------------------------------------------------------
        # Dry Run
        # ---------------------------------------------------------

        if dry_run:
            if fehler_liste:
                self.stdout.write(
                    self.style.ERROR(
                        "Dry-Run beendet. "
                        "Die Excel-Datei enthält Fehler. "
                        "Es wurden keine Daten gespeichert."
                    )
                )

            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        "Dry-Run erfolgreich. "
                        "Es wurden keine Daten gespeichert."
                    )
                )

            return

        # ---------------------------------------------------------
        # Ohne --replace nichts verändern
        # ---------------------------------------------------------

        if not replace:
            raise CommandError(
                "Kein Import durchgeführt.\n"
                "Zuerst mit --dry-run prüfen.\n"
                "Für den echten Import anschließend --replace verwenden."
            )

        # ---------------------------------------------------------
        # Bei Fehlern kein echter Import
        # ---------------------------------------------------------

        if fehler_liste:
            raise CommandError(
                "Der Import wurde abgebrochen, weil die Excel-Datei Fehler enthält."
            )

        # ---------------------------------------------------------
        # Bestehenden Bestand ersetzen
        # ---------------------------------------------------------

        try:
            with transaction.atomic():

                # Aktivitäten können Artikel referenzieren.
                # Deshalb löschen wir nur Artikel ohne geschützte Referenzen.
                geschuetzte_artikel = Artikel.objects.filter(
                    aktivitaet__isnull=False
                ).distinct()

                if geschuetzte_artikel.exists():
                    raise CommandError(
                        "Der bestehende Lagerbestand kann nicht ersetzt werden, "
                        "weil Aktivitäten auf Artikel verweisen.\n"
                        "Zuerst muss entschieden werden, wie mit dem "
                        "Aktivitätsprotokoll umgegangen werden soll."
                    )

                Artikel.objects.all().delete()

                # -------------------------------------------------
                # Neue Artikel anlegen
                # -------------------------------------------------

                for row in rows:
                    lagerort, _ = Lagerort.objects.get_or_create(
                        name=row.lagerort
                    )

                    artikel = Artikel(
                        bereich=row.bereich,
                        bezeichnung=row.bezeichnung,
                        art=row.art,
                        bezug=row.bezug,
                        typ=row.typ,
                        lagerort=lagerort,
                        menge=row.menge,
                        mengenangabe_original=row.mengenangabe_original,
                        einheit=row.einheit,
                        inventarnummer=row.inventarnummer,
                        geraetenummer=row.geraetenummer,
                        hersteller_lieferant=row.hersteller_lieferant,
                        zustand=row.zustand,
                        bestandsstatus=row.bestandsstatus,
                        import_quelle=row.quelle,
                        import_zeile=row.excel_zeile,
                    )

                    artikel.full_clean()
                    artikel.save()

        except ValidationError as exc:
            raise CommandError(
                f"Validierungsfehler beim Import:\n{exc}\n"
                "Der gesamte Import wurde zurückgerollt."
            ) from exc

        # ---------------------------------------------------------
        # Erfolg
        # ---------------------------------------------------------

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(rows)} Artikel wurden erfolgreich importiert."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "'Weilimdorf' wurde ignoriert."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "EK, Summe, Jahr und Änderung wurden nicht importiert."
            )
        )