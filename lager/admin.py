from django.contrib import admin
from django.db import models, transaction

from .models import Artikel, Lagerort, Aktivitaet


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

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            old = None
            if change:
                Artikel.objects.filter(pk=obj.pk).update(menge=models.F('menge'))
                old = Artikel.objects.get(pk=obj.pk).menge
            super().save_model(request, obj, form, change)
            if old != obj.menge:
                Aktivitaet.objects.create(
                    benutzer=request.user, benutzername=request.user.get_username(),
                    aktion='menge', artikel=obj, bezeichnung=obj.bezeichnung,
                    bereich=obj.bereich, lagerort=obj.lagerort.name,
                    einheit=obj.get_einheit_display(), vorher=old, nachher=obj.menge,
                )


@admin.register(Aktivitaet)
class AktivitaetAdmin(admin.ModelAdmin):
    list_display = ('erstellt_am', 'benutzername', 'aktion', 'bezeichnung', 'vorher', 'nachher')
    list_filter = ('aktion', 'bereich')
    search_fields = ('bezeichnung', 'benutzername')
    readonly_fields = tuple(field.name for field in Aktivitaet._meta.fields)

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('lager.view_all_aktivitaet')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False