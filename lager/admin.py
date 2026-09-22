from django.contrib import admin
from django.db import models, transaction

from .models import (
    Aktivitaet,
    Artikel,
    Lagerbewegung,
    Lagerort,
    Projekt,
)


@admin.register(Lagerort)
class LagerortAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "beschreibung",
        "erstellt_am",
    )

    search_fields = (
        "name",
        "beschreibung",
    )

    ordering = ("name",)


@admin.register(Artikel)
class ArtikelAdmin(admin.ModelAdmin):
    list_display = (
        "bezeichnung",
        "art",
        "bezug",
        "typ",
        "lagerort",
        "menge",
        "einheit",
        "zustand",
        "bestandsstatus",
    )

    list_filter = (
        "art",
        "bestandsstatus",
        "zustand",
        "lagerort",
        "bezug",
        "typ",
        "einheit",
    )

    search_fields = (
        "bezeichnung",
        "bezug",
        "typ",
        "lagerort__name",
        "lagerplatz",
        "inventarnummer",
        "geraetenummer",
        "hersteller_lieferant",
        "notiz",
    )

    fieldsets = (
        (
            "Artikel",
            {
                "fields": (
                    "bezeichnung",
                    "art",
                    "bezug",
                    "typ",
                ),
            },
        ),
        (
            "Bestand",
            {
                "fields": (
                    "lagerort",
                    "lagerplatz",
                    "menge",
                    "einheit",
                    "bestandsstatus",
                    "zustand",
                ),
            },
        ),
        (
            "Identifikation",
            {
                "fields": (
                    "inventarnummer",
                    "geraetenummer",
                    "hersteller_lieferant",
                ),
            },
        ),
        (
            "Zusätzliche Informationen",
            {
                "fields": (
                    "notiz",
                    "aktualisiert_am",
                ),
            },
        ),
    )

    readonly_fields = (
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

    def save_model(
        self,
        request,
        obj,
        form,
        change,
    ):
        with transaction.atomic():
            old = None

            if change:
                Artikel.objects.filter(
                    pk=obj.pk
                ).update(
                    menge=models.F("menge")
                )

                old = Artikel.objects.get(
                    pk=obj.pk
                ).menge

            super().save_model(
                request,
                obj,
                form,
                change,
            )

            if old != obj.menge:
                Aktivitaet.objects.create(
                    benutzer=request.user,
                    benutzername=request.user.get_username(),
                    aktion=Aktivitaet.Aktion.MENGE,
                    artikel=obj,
                    bezeichnung=obj.bezeichnung,
                    bereich=obj.bereich,
                    lagerort=obj.lagerort.name,
                    einheit=obj.get_einheit_display(),
                    vorher=old,
                    nachher=obj.menge,
                )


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
        obj.zuletzt_geaendert_von = request.user

        super().save_model(
            request,
            obj,
            form,
            change,
        )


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
        "artikel__inventarnummer",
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


@admin.register(Aktivitaet)
class AktivitaetAdmin(admin.ModelAdmin):
    list_display = (
        "erstellt_am",
        "benutzername",
        "aktion",
        "bezeichnung",
        "vorher",
        "nachher",
    )

    list_filter = (
        "aktion",
        "bereich",
    )

    search_fields = (
        "bezeichnung",
        "benutzername",
    )

    readonly_fields = tuple(
        field.name
        for field in Aktivitaet._meta.fields
    )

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