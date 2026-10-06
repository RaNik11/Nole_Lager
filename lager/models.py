from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


# ============================================================
# LAGERORTE
# ============================================================


class Lagerort(models.Model):
    name = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        verbose_name="Lagerort",
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Erstellt am",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Lagerort"
        verbose_name_plural = "Lagerorte"

    def __str__(self) -> str:
        return self.name


# ============================================================
# GÖPPINGEN
# ============================================================


class Artikel(models.Model):
    """
    Lagerposition aus dem Tabellenblatt 'Göppingen'.

    Übernommen werden ausschließlich:

    - Bezeichnung
    - Einheit
    - Stück
    - Vorräte/Maschinen
    - Lagerort
    - Bezug
    """

    bezeichnung = models.CharField(
        max_length=255,
        db_index=True,
        verbose_name="Bezeichnung",
    )

    einheit = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Einheit",
    )

    menge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
        ],
        verbose_name="Stück / Menge",
    )

    gruppe = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        verbose_name="Vorräte / Maschinen",
    )

    lagerort = models.ForeignKey(
        Lagerort,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="artikel",
        verbose_name="Lagerort",
    )

    bezug = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name="Bezug",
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

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Erstellt am",
    )

    class Meta:
        ordering = [
            "bezeichnung",
            "lagerort",
        ]

        verbose_name = "Lagerartikel"
        verbose_name_plural = "Lagerartikel"

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(menge__isnull=True)
                    | models.Q(menge__gte=0)
                ),
                name="artikel_menge_nicht_negativ",
            ),
            models.UniqueConstraint(
                fields=[
                    "import_quelle",
                    "import_zeile",
                ],
                condition=(
                    models.Q(import_quelle__gt="")
                    & models.Q(import_zeile__isnull=False)
                ),
                name="artikel_eindeutige_importzeile",
            ),
        ]

    def __str__(self) -> str:
        return self.bezeichnung


# ============================================================
# GERÄTE
# ============================================================


class Geraet(models.Model):
    """
    Gerät aus dem Tabellenblatt 'Geräte'.

    Die Excel-Spalte 'Änderung' wird bewusst nicht gespeichert.

    Die drei Excel-Spalten:
        funkt.-fähig
        defekt
        schrott

    werden zu einem sauberen Zustand zusammengeführt.
    """

    class Zustand(models.TextChoices):
        FUNKTIONSFAEHIG = (
            "funktionsfaehig",
            "Funktionsfähig",
        )
        DEFEKT = (
            "defekt",
            "Defekt",
        )
        SCHROTT = (
            "schrott",
            "Schrott",
        )
        UNBEKANNT = (
            "unbekannt",
            "Unbekannt",
        )

    bezeichnung = models.CharField(
        max_length=255,
        db_index=True,
        verbose_name="Gerätebezeichnung",
    )

    bezug = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name="Bezug",
    )

    lagerort = models.ForeignKey(
        Lagerort,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="geraete",
        verbose_name="Lagerort",
    )

    typ = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name="Typ",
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

    inventarnummer = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        verbose_name="Inventarnummer",
    )

    seriennummer = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name="Serien- / Gerätenummer",
    )

    hersteller_lieferant = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name="Hersteller / Lieferant",
    )

    zustand = models.CharField(
        max_length=20,
        choices=Zustand.choices,
        default=Zustand.UNBEKANNT,
        db_index=True,
        verbose_name="Zustand",
    )

    ek = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
        ],
        verbose_name="EK",
    )

    summe = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
        ],
        verbose_name="Summe",
    )

    division = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        verbose_name="Division",
    )

    jahr = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Jahr",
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

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Erstellt am",
    )

    class Meta:
        ordering = [
            "bezeichnung",
            "inventarnummer",
        ]

        verbose_name = "Gerät"
        verbose_name_plural = "Geräte"

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(menge__isnull=True)
                    | models.Q(menge__gte=0)
                ),
                name="geraet_menge_nicht_negativ",
            ),
            models.UniqueConstraint(
                fields=[
                    "import_quelle",
                    "import_zeile",
                ],
                condition=(
                    models.Q(import_quelle__gt="")
                    & models.Q(import_zeile__isnull=False)
                ),
                name="geraet_eindeutige_importzeile",
            ),
        ]

    def __str__(self) -> str:
        if self.inventarnummer:
            return (
                f"{self.bezeichnung} "
                f"({self.inventarnummer})"
            )

        return self.bezeichnung


# ============================================================
# PROJEKTE
# ============================================================


class Projekt(models.Model):
    class Status(models.TextChoices):
        AKTIV = "aktiv", "Aktiv"
        ABGESCHLOSSEN = (
            "abgeschlossen",
            "Abgeschlossen",
        )

    name = models.CharField(
        max_length=200,
        verbose_name="Projektname",
    )

    nummer = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        verbose_name="Projektnummer",
    )

    adresse = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Adresse",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AKTIV,
        db_index=True,
        verbose_name="Status",
    )

    zuletzt_geaendert_von = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="zuletzt_geaenderte_projekte",
        verbose_name="Zuletzt geändert von",
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Erstellt am",
    )

    aktualisiert_am = models.DateTimeField(
        auto_now=True,
        db_index=True,
        verbose_name="Aktualisiert am",
    )

    class Meta:
        ordering = [
            "-aktualisiert_am",
            "nummer",
        ]

        verbose_name = "Projekt"
        verbose_name_plural = "Projekte"

    def __str__(self) -> str:
        return f"{self.nummer} – {self.name}"


# ============================================================
# LAGERBEWEGUNGEN
# ============================================================


class Lagerbewegung(models.Model):
    class Aktion(models.TextChoices):
        ENTNEHMEN = (
            "entnehmen",
            "Entnehmen",
        )
        ZURUECKGEBEN = (
            "zurueckgeben",
            "Zurückgeben",
        )
        KORREKTUR = (
            "korrektur",
            "Bestand korrigieren",
        )

    artikel = models.ForeignKey(
        Artikel,
        on_delete=models.PROTECT,
        related_name="lagerbewegungen",
        verbose_name="Artikel",
    )

    projekt = models.ForeignKey(
        Projekt,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="lagerbewegungen",
        verbose_name="Projekt",
    )

    aktion = models.CharField(
        max_length=20,
        choices=Aktion.choices,
        db_index=True,
        verbose_name="Aktion",
    )

    menge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.01")
            ),
        ],
        verbose_name="Menge",
    )

    einheit = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Einheit",
    )

    bestand_vorher = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Bestand vorher",
    )

    bestand_nachher = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Bestand nachher",
    )

    benutzer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lagerbewegungen",
        verbose_name="Benutzer",
    )

    benutzername = models.CharField(
        max_length=150,
        verbose_name="Benutzername",
    )

    notiz = models.TextField(
        blank=True,
        verbose_name="Notiz",
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Zeitpunkt",
    )

    class Meta:
        ordering = [
            "-erstellt_am",
            "-pk",
        ]

        verbose_name = "Lagerbewegung"
        verbose_name_plural = "Lagerbewegungen"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    menge__gt=0,
                ),
                name="lagerbewegung_menge_positiv",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "projekt",
                    "artikel",
                    "aktion",
                ],
                name="lagerbew_proj_art_akt",
            ),
        ]

    def __str__(self) -> str:
        projekt = (
            self.projekt.name
            if self.projekt
            else "Ohne Projekt"
        )

        return (
            f"{self.get_aktion_display()}: "
            f"{self.artikel} – "
            f"{self.menge} {self.einheit} "
            f"({projekt})"
        )


# ============================================================
# AKTIVITÄTEN
# ============================================================


class Aktivitaet(models.Model):
    class Aktion(models.TextChoices):
        MENGE = (
            "menge",
            "Bestandsänderung",
        )
        LOGIN = (
            "login",
            "Anmeldung",
        )
        LOGOUT = (
            "logout",
            "Abmeldung",
        )

    benutzer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    benutzername = models.CharField(
        max_length=150,
    )

    aktion = models.CharField(
        max_length=12,
        choices=Aktion.choices,
    )

    artikel = models.ForeignKey(
        Artikel,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )

    geraet = models.ForeignKey(
        Geraet,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )

    bezeichnung = models.CharField(
        max_length=255,
        blank=True,
    )

    lagerort = models.CharField(
        max_length=150,
        blank=True,
    )

    einheit = models.CharField(
        max_length=50,
        blank=True,
    )

    vorher = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    nachher = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        ordering = [
            "-erstellt_am",
            "-pk",
        ]

        verbose_name = "Aktivität"
        verbose_name_plural = "Aktivitäten"

        default_permissions = (
            "view",
        )

        permissions = [
            (
                "view_all_aktivitaet",
                "Alle Aktivitäten ansehen",
            ),
        ]

    @property
    def differenz(self):
        if (
            self.vorher is None
            or self.nachher is None
        ):
            return None

        return (
            self.nachher
            - self.vorher
        )

    def __str__(self) -> str:
        return (
            f"{self.benutzername}: "
            f"{self.get_aktion_display()} "
            f"{self.bezeichnung}"
        )