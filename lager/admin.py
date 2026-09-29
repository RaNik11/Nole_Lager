from django import forms
from django.contrib import admin
from django.db import transaction

from .models import (
    Aktivitaet,
    Artikel,
    Lagerbewegung,
    Lagerort,
    Projekt,
)


class ArtikelAdminForm(forms.ModelForm):
    class Meta:
        model = Artikel
        fields = "__all__"

    def __init__(
        self,
        *args,
        **kwargs,
    ):
        super().__init__(
            *args,
            **kwargs,
        )

        bereich_field = self.fields.get(
            "bereich"
        )

        if bereich_field is not None:
            bereich_field.required = True

            if (
                not self.instance.pk
                and not self.initial.get("bereich")
            ):
                self.initial["bereich"] = (
                    Artikel.Bereich.INNEN
                )

    def clean_bereich(self):
        bereich = self.cleaned_data.get(
            "bereich"
        )

        if not bereich:
            raise forms.ValidationError(
                "Bitte einen Bereich auswählen."
            )

        return bereich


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

    ordering = (
        "name",
    )

    list_per_page = 50


@admin.register(Artikel)
class ArtikelAdmin(admin.ModelAdmin):
    form = ArtikelAdminForm

    list_display = (
        "bezeichnung",
        "bereich",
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
        "bereich",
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
                    (
                        "bereich",
                        "art",
                    ),
                    (
                        "bezug",
                        "typ",
                    ),
                ),
            },
        ),
        (
            "Bestand",
            {
                "fields": (
                    "lagerort",
                    "lagerplatz",
                    (
                        "menge",
                        "einheit",
                    ),
                    (
                        "bestandsstatus",
                        "zustand",
                    ),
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

    date_hierarchy = (
        "aktualisiert_am"
    )

    empty_value_display = "—"

    def get_changeform_initial_data(
        self,
        request,
    ):
        initial = super().get_changeform_initial_data(
            request
        )

        initial.setdefault(
            "bereich",
            Artikel.Bereich.INNEN,
        )

        initial.setdefault(
            "art",
            Artikel.ArtikelArt.MATERIAL,
        )

        initial.setdefault(
            "einheit",
            Artikel.Einheit.STUECK,
        )

        initial.setdefault(
            "bestandsstatus",
            Artikel.Bestandsstatus.VORHANDEN,
        )

        return initial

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
                .filter(pk=obj.pk)
                .values_list(
                    "menge",
                    flat=True,
                )
                .first()
            )

        # Zusätzliche Sicherheit:
        # Ein Artikel aus dem Admin darf
        # niemals ohne Bereich gespeichert werden.
        if not obj.bereich:
            obj.bereich = (
                Artikel.Bereich.INNEN
            )

        with transaction.atomic():
            super().save_model(
                request,
                obj,
                form,
                change,
            )

            if old_menge != obj.menge:
                Aktivitaet.objects.create(
                    benutzer=request.user,
                    benutzername=(
                        request.user.get_username()
                    ),
                    aktion=(
                        Aktivitaet.Aktion.MENGE
                    ),
                    artikel=obj,
                    bezeichnung=(
                        obj.bezeichnung
                    ),
                    bereich=obj.bereich,
                    lagerort=(
                        obj.lagerort.name
                    ),
                    einheit=(
                        obj.get_einheit_display()
                    ),
                    vorher=old_menge,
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

    date_hierarchy = (
        "aktualisiert_am"
    )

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

    date_hierarchy = (
        "erstellt_am"
    )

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
        "bereich",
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
        for field
        in Aktivitaet._meta.fields
    )

    ordering = (
        "-erstellt_am",
        "-pk",
    )

    list_per_page = 50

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