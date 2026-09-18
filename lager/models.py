from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Lagerort(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Bezeichnung",
    )

    beschreibung = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Beschreibung",
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Erstellt am",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Lagerort"
        verbose_name_plural = "Lagerorte"

    def __str__(self):
        return self.name


class Artikel(models.Model):
    class Bereich(models.TextChoices):
        AUSSEN = "aussen", "Bestand Aussen"
        INNEN = "innen", "Bestand Innen"
        WERKZEUGE = "werkzeuge", "Werkzeuge"
        FEHLENDE = "fehlende", "Fehlende"
    class ArtikelArt(models.TextChoices):
        MATERIAL = "material", "Material"
        WERKZEUG = "werkzeug", "Werkzeug"
        UNGEKLAERT = "ungeklaert", "Ungeklärt"

    class Zustand(models.TextChoices):
        FUNKTIONSFAEHIG = "funktionsfaehig", "Funktionsfähig"
        DEFEKT = "defekt", "Defekt"
        SCHROTT = "schrott", "Schrott"

    class Bestandsstatus(models.TextChoices):
        VORHANDEN = "vorhanden", "Vorhanden"
        FEHLEND = "fehlend", "Fehlend"

    class Einheit(models.TextChoices):
        STUECK = "stk", "Stück"
        METER = "m", "Meter"
        ZENTIMETER = "cm", "Zentimeter"
        QUADRATMETER = "m2", "Quadratmeter"
        KILOGRAMM = "kg", "Kilogramm"
        LITER = "liter", "Liter"
        PACK = "pack", "Pack"
        SACK = "sack", "Sack"
        PAAR = "paar", "Paar"
        KISTE = "kiste", "Kiste"
        KANISTER = "kanister", "Kanister"
        SET = "set", "Set"
        PAUSCHAL = "pauschal", "Pauschal"
        KARTON = "karton", "Karton"
        EIMER = "eimer", "Eimer"
        GASFLASCHE = "gasflasche", "Gasflasche"
        SONSTIGES = "sonstiges", "Sonstiges"

    bereich = models.CharField(
        max_length=20,
        choices=Bereich.choices,
        blank=True,
        default="",
        db_index=True,
        verbose_name="Bereich",
        help_text="Bereich der Lagerverwaltung, unabhängig vom Lagerort",
    )
    bezeichnung = models.CharField(
        max_length=255,
        verbose_name="Bezeichnung",
    )

    art = models.CharField(
        max_length=20,
        choices=ArtikelArt.choices,
        db_index=True,
        verbose_name="Artikelart",
    )

    bezug = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        verbose_name="Bezug",
        help_text="Zum Beispiel SHK, Lüftung, Bau oder Messgerät",
    )

    typ = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        verbose_name="Typ",
        help_text="Zum Beispiel Gerüst, Vorräte, Maschinen oder Modellbezeichnung",
    )

    lagerort = models.ForeignKey(
        Lagerort,
        on_delete=models.PROTECT,
        related_name="artikel",
        verbose_name="Lagerort",
    )

    lagerplatz = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Lagerplatz",
        help_text="Zum Beispiel Regal A, Karton 4 oder Container 2",
    )

    menge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
        ],
        verbose_name="Menge",
    )
    mengenangabe_original = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Ursprüngliche Mengenangabe",
        help_text="Unveränderte Mengenangabe aus der Excel-Datei",
    )

    einheit = models.CharField(
        max_length=20,
        choices=Einheit.choices,
        default=Einheit.STUECK,
        verbose_name="Einheit",
    )

    inventarnummer = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        verbose_name="Inventarnummer",
    )

    geraetenummer = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        verbose_name="Serien- / Gerätenummer",
    )

    hersteller_lieferant = models.CharField(
        max_length=200,
        blank=True,
        db_index=True,
        verbose_name="Hersteller / Lieferant",
    )

    zustand = models.CharField(
        max_length=20,
        choices=Zustand.choices,
        blank=True,
        default="",
        db_index=True,
        verbose_name="Zustand",
        help_text="Für Materialien kann dieses Feld leer bleiben",
    )

    bestandsstatus = models.CharField(
        max_length=20,
        choices=Bestandsstatus.choices,
        default=Bestandsstatus.VORHANDEN,
        db_index=True,
        verbose_name="Bestandsstatus",
    )

    notiz = models.TextField(
        blank=True,
        verbose_name="Notiz",
    )
    import_quelle = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        verbose_name="Importquelle",
    )

    import_zeile = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Excel-Zeile",
    )

    aktualisiert_am = models.DateTimeField(
        auto_now=True,
        verbose_name="Aktualisiert am",
    )

    class Meta:
        ordering = [
            "bezeichnung",
            "lagerort",
        ]

        verbose_name = "Artikel"
        verbose_name_plural = "Artikel"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(menge__gte=0),
                name="artikel_menge_nicht_negativ",
            ),

            models.UniqueConstraint(
                fields=[
                    "import_quelle",
                    "import_zeile",
                ],
                condition=models.Q(
                    import_quelle__gt="",
                    import_zeile__isnull=False,
                ),
                name="artikel_eindeutige_importzeile",
            ),
        ]
    def __str__(self):
        return self.bezeichnung