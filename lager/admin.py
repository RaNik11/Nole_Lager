from django.contrib import admin
from django.db import transaction

from .models import (
    Aktivitaet,
    Artikel,
    Geraet,
    Lagerbewegung,
    Lagerort,
    Projekt,
)


# ============================================================
# LAGERORTE
# ============================================================


@admin.register(Lagerort)
class LagerortAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "erstellt_am",
    )

    search_fields = (
        "name",
    )

    readonly_fields = (
        "erstellt_am",
    )

    ordering = (
        "name",
    )

    list_per_page = 50


# ============================================================
# ARTIKEL / GÖPPINGEN
# ============================================================


@admin.register(Artikel)
class ArtikelAdmin(admin.ModelAdmin):
    list_display = (
        "bezeichnung",
        "einheit",
        "menge",
        "gruppe",
        "lagerort",
        "bezug",
        "aktualisiert_am",
    )

    list_filter = (
        "gruppe",
        "lagerort",
        "einheit",
    )

    search_fields = (
        "bezeichnung",
        "bezug",
        "gruppe",
        "lagerort__name",
        "einheit",
    )

    fieldsets = (
        (
            "Artikel",
            {
                "fields": (
                    "bezeichnung",
                    "gruppe",
                    "bezug",
                ),
            },
        ),
        (
            "Bestand",
            {
                "fields": (
                    "lagerort",
                    (
                        "menge",
                        "einheit",
                    ),
                ),
            },
        ),
        (
            "Import",
            {
                "fields": (
                    "import_quelle",
                    "import_zeile",
                ),
            },
        ),
        (
            "System",
            {
                "fields": (
                    "erstellt_am",
                    "aktualisiert_am",
                ),
            },
        ),
    )

    readonly_fields = (
        "erstellt_am",
        "aktualisiert_am",
    )

    ordering = (
        "bezeichnung",
    )

    list_select_related = (
        "lagerort",
    )

    list_per_page = 50

    date_hierarchy = "aktualisiert_am"

    empty_value_display = "—"

    def save_model(
        self,
        request,
        obj,
        form,
        change,
    ):
        old_menge = None

        if change and obj.pk:
            old_menge = (
                Artikel.objects
                .filter(
                    pk=obj.pk
                )
                .values_list(
                    "menge",
                    flat=True,
                )
                .first()
            )

        with transaction.atomic():
            super().save_model(
                request,
                obj,
                form,
                change,
            )

            if old_menge != obj.menge:
                lagerort = ""

                if obj.lagerort:
                    lagerort = obj.lagerort.name

                Aktivitaet.objects.create(
                    benutzer=request.user,
                    benutzername=(
                        request.user
                        .get_username()
                    ),
                    aktion=(
                        Aktivitaet
                        .Aktion
                        .MENGE
                    ),
                    artikel=obj,
                    geraet=None,
                    bezeichnung=obj.bezeichnung,
                    lagerort=lagerort,
                    einheit=obj.einheit,
                    vorher=old_menge,
                    nachher=obj.menge,
                )


# ============================================================
# GERÄTE
# ============================================================


@admin.register(Geraet)
class GeraetAdmin(admin.ModelAdmin):
    list_display = (
        "bezeichnung",
        "typ",
        "menge",
        "lagerort",
        "inventarnummer",
        "seriennummer",
        "hersteller_lieferant",
        "zustand",
        "division",
        "jahr",
        "aktualisiert_am",
    )

    list_filter = (
        "zustand",
        "lagerort",
        "division",
        "jahr",
        "hersteller_lieferant",
    )

    search_fields = (
        "bezeichnung",
        "bezug",
        "typ",
        "lagerort__name",
        "inventarnummer",
        "seriennummer",
        "hersteller_lieferant",
        "division",
    )

    fieldsets = (
        (
            "Gerät",
            {
                "fields": (
                    "bezeichnung",
                    "typ",
                    "bezug",
                ),
            },
        ),
        (
            "Bestand und Lagerort",
            {
                "fields": (
                    "lagerort",
                    "menge",
                    "zustand",
                ),
            },
        ),
        (
            "Identifikation",
            {
                "fields": (
                    "inventarnummer",
                    "seriennummer",
                    "hersteller_lieferant",
                ),
            },
        ),
        (
            "Kaufmännische Daten",
            {
                "fields": (
                    "ek",
                    "summe",
                    "division",
                    "jahr",
                ),
            },
        ),
        (
            "Import",
            {
                "fields": (
                    "import_quelle",
                    "import_zeile",
                ),
            },
        ),
        (
            "System",
            {
                "fields": (
                    "erstellt_am",
                    "aktualisiert_am",
                ),
            },
        ),
    )

    readonly_fields = (
        "erstellt_am",
        "aktualisiert_am",
    )

    ordering = (
        "bezeichnung",
        "inventarnummer",
    )

    list_select_related = (
        "lagerort",
    )

    list_per_page = 50

    date_hierarchy = "aktualisiert_am"

    empty_value_display = "—"

    def save_model(
        self,
        request,
        obj,
        form,
        change,
    ):
        old_menge = None

        if change and obj.pk:
            old_menge = (
                Geraet.objects
                .filter(
                    pk=obj.pk
                )
                .values_list(
                    "menge",
                    flat=True,
                )
                .first()
            )

        with transaction.atomic():
            super().save_model(
                request,
                obj,
                form,
                change,
            )

            if old_menge != obj.menge:
                lagerort = ""

                if obj.lagerort:
                    lagerort = obj.lagerort.name

                Aktivitaet.objects.create(
                    benutzer=request.user,
                    benutzername=(
                        request.user
                        .get_username()
                    ),
                    aktion=(
                        Aktivitaet
                        .Aktion
                        .MENGE
                    ),
                    artikel=None,
                    geraet=obj,
                    bezeichnung=obj.bezeichnung,
                    lagerort=lagerort,
                    einheit="",
                    vorher=old_menge,
                    nachher=obj.menge,
                )


# ============================================================
# PROJEKTE
# ============================================================


@admin.register(Projekt)
class ProjektAdmin(admin.ModelAdmin):
    list_display = (
        "nummer",
        "name",
        "adresse",
        "status",
        "zuletzt_geaendert_von",
        "aktualisiert_am",
    )

    list_filter = (
        "status",
    )

    search_fields = (
        "nummer",
        "name",
        "adresse",
    )

    readonly_fields = (
        "erstellt_am",
        "aktualisiert_am",
        "zuletzt_geaendert_von",
    )

    ordering = (
        "-aktualisiert_am",
        "nummer",
    )

    list_select_related = (
        "zuletzt_geaendert_von",
    )

    list_per_page = 50

    date_hierarchy = "aktualisiert_am"

    def save_model(
        self,
        request,
        obj,
        form,
        change,
    ):
        obj.zuletzt_geaendert_von = (
            request.user
        )

        super().save_model(
            request,
            obj,
            form,
            change,
        )


# ============================================================
# LAGERBEWEGUNGEN
# ============================================================


@admin.register(Lagerbewegung)
class LagerbewegungAdmin(admin.ModelAdmin):
    list_display = (
        "erstellt_am",
        "artikel",
        "aktion",
        "menge",
        "einheit",
        "projekt",
        "bestand_vorher",
        "bestand_nachher",
        "benutzername",
    )

    list_filter = (
        "aktion",
        "projekt",
        "einheit",
        "erstellt_am",
    )

    search_fields = (
        "artikel__bezeichnung",
        "artikel__bezug",
        "artikel__gruppe",
        "artikel__lagerort__name",
        "projekt__name",
        "projekt__nummer",
        "benutzername",
        "notiz",
    )

    readonly_fields = (
        "artikel",
        "projekt",
        "aktion",
        "menge",
        "einheit",
        "bestand_vorher",
        "bestand_nachher",
        "benutzer",
        "benutzername",
        "notiz",
        "erstellt_am",
    )

    list_select_related = (
        "artikel",
        "projekt",
        "benutzer",
    )

    ordering = (
        "-erstellt_am",
        "-pk",
    )

    date_hierarchy = "erstellt_am"

    list_per_page = 50

    def has_add_permission(
        self,
        request,
    ):
        return False

    def has_change_permission(
        self,
        request,
        obj=None,
    ):
        return False

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):
        return False


# ============================================================
# AKTIVITÄTEN
# ============================================================


@admin.register(Aktivitaet)
class AktivitaetAdmin(admin.ModelAdmin):
    list_display = (
        "erstellt_am",
        "benutzername",
        "aktion",
        "bezeichnung",
        "quelle",
        "lagerort",
        "vorher",
        "nachher",
    )

    list_filter = (
        "aktion",
        "erstellt_am",
    )

    search_fields = (
        "bezeichnung",
        "benutzername",
        "lagerort",
    )

    readonly_fields = tuple(
        field.name
        for field
        in Aktivitaet._meta.fields
    )

    ordering = (
        "-erstellt_am",
        "-pk",
    )

    list_select_related = (
        "benutzer",
        "artikel",
        "geraet",
    )

    list_per_page = 50

    date_hierarchy = "erstellt_am"

    @admin.display(
        description="Bereich",
    )
    def quelle(
        self,
        obj,
    ):
        if obj.geraet_id:
            return "Geräte"

        if obj.artikel_id:
            return "Göppingen"

        return "—"

    def has_view_permission(
        self,
        request,
        obj=None,
    ):
        return request.user.has_perm(
            "lager.view_all_aktivitaet"
        )

    def has_add_permission(
        self,
        request,
    ):
        return False

    def has_change_permission(
        self,
        request,
        obj=None,
    ):
        return False

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):
        return False