from django.contrib import admin

from .models import Artikel, Lagerort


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