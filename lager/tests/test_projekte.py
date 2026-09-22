from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from lager.models import (
    Artikel,
    Lagerbewegung,
    Lagerort,
    Projekt,
)


User = get_user_model()


class ProjektAnsichtenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="projekt_test",
            password="test12345",
        )

        self.client.force_login(
            self.user
        )

        self.lagerort = Lagerort.objects.create(
            name="Testlager Projekte",
        )

        self.artikel = Artikel.objects.create(
            bezeichnung="Wickelfalzrohr DN 125",
            bereich=Artikel.Bereich.INNEN,
            menge=Decimal("10.00"),
            einheit=Artikel.Einheit.STUECK,
            lagerort=self.lagerort,
        )

        self.projekt = Projekt.objects.create(
            name="Rathaus Gerlingen",
            nummer="PR-001",
            adresse="Gerlingen",
            status=Projekt.Status.AKTIV,
        )

        self.abgeschlossenes_projekt = (
            Projekt.objects.create(
                name="Altes Projekt",
                nummer="PR-002",
                adresse="Stuttgart",
                status=Projekt.Status.ABGESCHLOSSEN,
            )
        )

    def create_bewegung(
        self,
        *,
        aktion,
        menge,
        vorher,
        nachher,
        projekt=None,
    ):
        return Lagerbewegung.objects.create(
            artikel=self.artikel,
            projekt=projekt,
            aktion=aktion,
            menge=Decimal(menge),
            einheit=self.artikel.einheit,
            bestand_vorher=Decimal(vorher),
            bestand_nachher=Decimal(nachher),
            benutzer=self.user,
            benutzername=self.user.username,
        )

    def test_projektliste_wird_angezeigt(self):
        response = self.client.get(
            reverse(
                "lager:projekte"
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Rathaus Gerlingen",
        )

        self.assertContains(
            response,
            "PR-001",
        )

        self.assertContains(
            response,
            "Gerlingen",
        )

        self.assertContains(
            response,
            "Altes Projekt",
        )

    def test_projekt_detail_wird_angezeigt(self):
        response = self.client.get(
            reverse(
                "lager:projekt_detail",
                args=[
                    self.projekt.pk,
                ],
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Rathaus Gerlingen",
        )

        self.assertContains(
            response,
            "PR-001",
        )

        self.assertContains(
            response,
            "Gerlingen",
        )

    def test_material_auf_projekt_wird_berechnet(self):
        self.create_bewegung(
            aktion=(
                Lagerbewegung.Aktion.ENTNEHMEN
            ),
            menge="5.00",
            vorher="10.00",
            nachher="5.00",
            projekt=self.projekt,
        )

        self.create_bewegung(
            aktion=(
                Lagerbewegung.Aktion.ZURUECKGEBEN
            ),
            menge="2.00",
            vorher="5.00",
            nachher="7.00",
            projekt=self.projekt,
        )

        response = self.client.get(
            reverse(
                "lager:projekt_detail",
                args=[
                    self.projekt.pk,
                ],
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Wickelfalzrohr DN 125",
        )

        materialien = (
            response.context[
                "materialien"
            ]
        )

        self.assertEqual(
            len(materialien),
            1,
        )

        material = materialien[0]

        self.assertEqual(
            material["artikel_id"],
            self.artikel.pk,
        )

        self.assertEqual(
            material["ausgegeben"],
            "5",
        )

        self.assertEqual(
            material["zurueck"],
            "2",
        )

        self.assertEqual(
            material["aktuell"],
            "3",
        )

    def test_vollstaendig_zurueckgegebenes_material_wird_nicht_als_aktiv_gezaehlt(self):
        self.create_bewegung(
            aktion=(
                Lagerbewegung.Aktion.ENTNEHMEN
            ),
            menge="3.00",
            vorher="10.00",
            nachher="7.00",
            projekt=self.projekt,
        )

        self.create_bewegung(
            aktion=(
                Lagerbewegung.Aktion.ZURUECKGEBEN
            ),
            menge="3.00",
            vorher="7.00",
            nachher="10.00",
            projekt=self.projekt,
        )

        response = self.client.get(
            reverse(
                "lager:projekt_detail",
                args=[
                    self.projekt.pk,
                ],
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.context[
                "material_anzahl"
            ],
            0,
        )

        self.assertEqual(
            response.context[
                "materialien"
            ],
            [],
        )

    def test_status_filter_aktiv(self):
        response = self.client.get(
            reverse(
                "lager:projekte"
            ),
            {
                "status": (
                    Projekt.Status.AKTIV
                ),
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Rathaus Gerlingen",
        )

        self.assertNotContains(
            response,
            "Altes Projekt",
        )

    def test_status_filter_abgeschlossen(self):
        response = self.client.get(
            reverse(
                "lager:projekte"
            ),
            {
                "status": (
                    Projekt.Status.ABGESCHLOSSEN
                ),
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Altes Projekt",
        )

        self.assertNotContains(
            response,
            "Rathaus Gerlingen",
        )

    def test_suche_nach_projektnummer(self):
        response = self.client.get(
            reverse(
                "lager:projekte"
            ),
            {
                "q": "PR-001",
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Rathaus Gerlingen",
        )

        self.assertNotContains(
            response,
            "Altes Projekt",
        )

    def test_projektseiten_verlangen_login(self):
        self.client.logout()

        liste_response = self.client.get(
            reverse(
                "lager:projekte"
            )
        )

        detail_response = self.client.get(
            reverse(
                "lager:projekt_detail",
                args=[
                    self.projekt.pk,
                ],
            )
        )

        self.assertEqual(
            liste_response.status_code,
            302,
        )

        self.assertEqual(
            detail_response.status_code,
            302,
        )

        self.assertIn(
            "/login/",
            liste_response.url,
        )

        self.assertIn(
            "/login/",
            detail_response.url,
        )