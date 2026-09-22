from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from lager.models import (
    Artikel,
    Lagerbewegung,
    Lagerort,
    Projekt,
)
from lager.views import projektbestand


User = get_user_model()


class LagerbewegungTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="lager_test",
            password="test12345",
        )

        permissions = Permission.objects.filter(
            codename__in=[
                "view_artikel",
                "change_artikel",
                "view_projekt",
                "view_lagerbewegung",
                "add_lagerbewegung",
            ]
        )

        self.user.user_permissions.add(
            *permissions
        )

        self.client.force_login(
            self.user
        )

        self.lagerort = Lagerort.objects.create(
            name="Testlager",
        )

        self.artikel = Artikel.objects.create(
            bezeichnung="Testmaterial",
            bereich=Artikel.Bereich.INNEN,
            menge=Decimal("10.00"),
            einheit=Artikel.Einheit.STUECK,
            lagerort=self.lagerort,
        )

        self.projekt = Projekt.objects.create(
            name="Rathaus Gerlingen",
            nummer="TEST-001",
            adresse="Gerlingen",
            status=Projekt.Status.AKTIV,
        )

        self.url = reverse(
            "lager:bewegung_erfassen",
            args=[
                "innen",
                self.artikel.pk,
            ],
        )

    def post_bewegung(
        self,
        *,
        aktion,
        menge,
        projekt=None,
        notiz="",
    ):
        daten = {
            "aktion": aktion,
            "menge": menge,
            "notiz": notiz,
        }

        if projekt is not None:
            daten["projekt"] = projekt.pk

        return self.client.post(
            self.url,
            data=daten,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def assert_bestand(self, erwartet):
        self.artikel.refresh_from_db()

        self.assertEqual(
            self.artikel.menge,
            Decimal(erwartet),
        )

    def test_entnehmen_reduziert_lagerbestand(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="2",
            projekt=self.projekt,
            notiz="Für Baustelle",
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "8.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            1,
        )

        bewegung = Lagerbewegung.objects.get()

        self.assertEqual(
            bewegung.aktion,
            Lagerbewegung.Aktion.ENTNEHMEN,
        )

        self.assertEqual(
            bewegung.menge,
            Decimal("2.00"),
        )

        self.assertEqual(
            bewegung.projekt,
            self.projekt,
        )

        self.assertEqual(
            bewegung.artikel,
            self.artikel,
        )

        self.assertEqual(
            bewegung.einheit,
            Artikel.Einheit.STUECK,
        )

        self.assertEqual(
            bewegung.bestand_vorher,
            Decimal("10.00"),
        )

        self.assertEqual(
            bewegung.bestand_nachher,
            Decimal("8.00"),
        )

        self.assertEqual(
            bewegung.notiz,
            "Für Baustelle",
        )

        self.assertEqual(
            bewegung.benutzer,
            self.user,
        )

        self.assertEqual(
            bewegung.benutzername,
            self.user.username,
        )

    def test_zurueckgeben_erhoeht_lagerbestand(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="3",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "7.00"
        )

        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ZURUECKGEBEN,
            menge="1",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "8.00"
        )

        self.assertEqual(
            projektbestand(
                self.projekt,
                self.artikel,
            ),
            Decimal("2.00"),
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            2,
        )

    def test_mehr_zurueckgeben_als_auf_projekt_wird_abgelehnt(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="2",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "8.00"
        )

        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ZURUECKGEBEN,
            menge="3",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            409,
        )

        self.assert_bestand(
            "8.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            1,
        )

        self.assertEqual(
            projektbestand(
                self.projekt,
                self.artikel,
            ),
            Decimal("2.00"),
        )

    def test_bestand_korrigieren_setzt_exakten_bestand(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.KORREKTUR,
            menge="7,5",
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "7.50"
        )

        bewegung = Lagerbewegung.objects.get()

        self.assertEqual(
            bewegung.aktion,
            Lagerbewegung.Aktion.KORREKTUR,
        )

        self.assertEqual(
            bewegung.menge,
            Decimal("2.50"),
        )

        self.assertEqual(
            bewegung.bestand_vorher,
            Decimal("10.00"),
        )

        self.assertEqual(
            bewegung.bestand_nachher,
            Decimal("7.50"),
        )

        self.assertIsNone(
            bewegung.projekt,
        )

    def test_defekt_reduziert_bestand(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.DEFEKT,
            menge="2",
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "8.00"
        )

        bewegung = Lagerbewegung.objects.get()

        self.assertEqual(
            bewegung.aktion,
            Lagerbewegung.Aktion.DEFEKT,
        )

        self.assertEqual(
            bewegung.menge,
            Decimal("2.00"),
        )

        self.assertEqual(
            bewegung.bestand_vorher,
            Decimal("10.00"),
        )

        self.assertEqual(
            bewegung.bestand_nachher,
            Decimal("8.00"),
        )

    def test_schrott_reduziert_bestand(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.SCHROTT,
            menge="4",
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assert_bestand(
            "6.00"
        )

        bewegung = Lagerbewegung.objects.get()

        self.assertEqual(
            bewegung.aktion,
            Lagerbewegung.Aktion.SCHROTT,
        )

        self.assertEqual(
            bewegung.menge,
            Decimal("4.00"),
        )

        self.assertEqual(
            bewegung.bestand_vorher,
            Decimal("10.00"),
        )

        self.assertEqual(
            bewegung.bestand_nachher,
            Decimal("6.00"),
        )

    def test_entnehmen_ohne_projekt_wird_abgelehnt(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="2",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assert_bestand(
            "10.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            0,
        )

    def test_mehr_entnehmen_als_lagerbestand_wird_abgelehnt(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="11",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            409,
        )

        self.assert_bestand(
            "10.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            0,
        )

        self.assertEqual(
            projektbestand(
                self.projekt,
                self.artikel,
            ),
            Decimal("0"),
        )

    def test_entnehmen_auf_abgeschlossenes_projekt_wird_abgelehnt(self):
        self.projekt.status = (
            Projekt.Status.ABGESCHLOSSEN
        )

        self.projekt.save(
            update_fields=[
                "status",
            ]
        )

        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="2",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            409,
        )

        self.assert_bestand(
            "10.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            0,
        )

    def test_projektbestand_entnommen_minus_zurueckgegeben(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="5",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ZURUECKGEBEN,
            menge="2",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        bestand = projektbestand(
            self.projekt,
            self.artikel,
        )

        self.assertEqual(
            bestand,
            Decimal("3.00"),
        )

        self.assert_bestand(
            "7.00"
        )

    def test_projekt_wird_als_zuletzt_geaendert_markiert(self):
        self.assertIsNone(
            self.projekt.zuletzt_geaendert_von
        )

        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="1",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.projekt.refresh_from_db()

        self.assertEqual(
            self.projekt.zuletzt_geaendert_von,
            self.user,
        )

    def test_defekt_mehr_als_bestand_wird_abgelehnt(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.DEFEKT,
            menge="11",
        )

        self.assertEqual(
            response.status_code,
            409,
        )

        self.assert_bestand(
            "10.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            0,
        )

    def test_negative_menge_wird_abgelehnt(self):
        response = self.post_bewegung(
            aktion=Lagerbewegung.Aktion.ENTNEHMEN,
            menge="-1",
            projekt=self.projekt,
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assert_bestand(
            "10.00"
        )

        self.assertEqual(
            Lagerbewegung.objects.count(),
            0,
        )