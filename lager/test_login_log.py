from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, Client
from django.urls import reverse
from .models import Artikel, Lagerort, Aktivitaet


class LoginLogTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('worker', password='a-strong-test-password')
        self.other = get_user_model().objects.create_user('other', password='a-strong-test-password')
        self.article = Artikel.objects.create(
            bezeichnung="Bogen",
            bereich=Artikel.Bereich.INNEN,
            art=Artikel.ArtikelArt.MATERIAL,
            lagerort=Lagerort.objects.create(name="Lager Innen"),
            menge=Decimal("4"),
        )

        self.url = reverse(
            "lager:menge_aendern",
            args=["innen", self.article.pk, "minus"],
        )
    def permit(self):
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label='lager', codename='change_artikel'))
        self.client.force_login(self.user)

    def test_anonymous_cannot_read_or_write(self):
        self.assertEqual(self.client.get('/').status_code, 302)
        self.assertEqual(self.client.post(self.url, HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 401)
        self.article.refresh_from_db()
        self.assertEqual(self.article.menge, 4)

    def test_read_only(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertNotContains(self.client.get('/'), 'class="quantity-form"')
        self.assertEqual(self.client.post(self.url).status_code, 403)

    def test_change_and_log(self):
        self.permit()
        response = self.client.post(self.url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['menge'], '3 Stück')
        log = Aktivitaet.objects.get(aktion='menge')
        self.assertEqual((log.vorher, log.nachher, log.benutzer_id), (4, 3, self.user.pk))

    def test_log_failure_rolls_back_stock(self):
        self.permit()
        with patch('lager.views.Aktivitaet.objects.create', side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url)
        self.article.refresh_from_db()
        self.assertEqual(self.article.menge, 4)

    def test_invalid_and_boundary_requests(self):
        self.permit()
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url.replace('minus', 'invalid')).status_code, 404)
        for amount in [None, Decimal('0'), Decimal('0.5')]:
            Artikel.objects.filter(pk=self.article.pk).update(menge=amount)
            self.assertEqual(self.client.post(self.url).status_code, 409)
        self.assertFalse(Aktivitaet.objects.filter(aktion='menge').exists())

    def test_upper_bound(self):
        self.permit()
        Artikel.objects.filter(pk=self.article.pk).update(menge=Decimal('9999999999.99'))
        self.assertEqual(self.client.post(self.url.replace('minus', 'plus')).status_code, 409)

    def test_history_visibility(self):
        Aktivitaet.objects.create(benutzer=self.other, benutzername='other', aktion='menge', bezeichnung='Secret item')
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get('/aktivitaeten/'), 'Secret item')
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label='lager', codename='view_all_aktivitaet'))
        self.assertContains(self.client.get('/aktivitaeten/'), 'Secret item')

    def test_login_logout_and_external_next(self):
        self.assertEqual(self.client.get('/login/').status_code, 200)
        response = self.client.post('/login/', {'username':'worker', 'password':'a-strong-test-password', 'next':'https://example.com/'})
        self.assertEqual(response.url, '/')
        self.assertTrue(Aktivitaet.objects.filter(aktion='login').exists())
        self.assertEqual(self.client.get('/logout/').status_code, 405)
        self.assertEqual(self.client.post('/logout/').status_code, 302)
        self.assertTrue(Aktivitaet.objects.filter(aktion='logout').exists())
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_csrf_required(self):
        self.permit()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url).status_code, 403)

    def test_filters_and_pagination(self):
        self.client.force_login(self.user)
        for _ in range(12):
            Aktivitaet.objects.create(benutzer=self.user, benutzername='worker', aktion='login')
        response = self.client.get('/aktivitaeten/?aktion=login&page=2&von=bad')
        self.assertEqual(len(response.context['page_obj']), 2)

    def test_admin_quantity_is_logged(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from .admin import ArtikelAdmin
        request = RequestFactory().post('/')
        request.user = self.user
        self.article.menge = Decimal('2.5')
        ArtikelAdmin(Artikel, admin.site).save_model(request, self.article, None, True)
        log = Aktivitaet.objects.get(aktion='menge')
        self.assertEqual((log.vorher, log.nachher), (Decimal('4'), Decimal('2.5')))

    def test_setup_roles(self):
        from django.core.management import call_command
        from django.contrib.auth.models import Group
        call_command('setup_lager_roles')
        self.user.groups.add(Group.objects.get(name='Lager – Mitarbeiter'))
        self.assertTrue(self.user.has_perm('lager.change_artikel'))