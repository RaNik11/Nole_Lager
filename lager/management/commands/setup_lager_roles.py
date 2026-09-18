from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = 'Erstellt Lagerrollen, ohne bestehende Gruppenrechte zu entfernen.'

    @transaction.atomic
    def handle(self, *args, **options):
        roles = {
            'Lager – Lesen': ['view_artikel', 'view_lagerort'],
            'Lager – Mitarbeiter': ['view_artikel', 'view_lagerort', 'change_artikel'],
            'Lager – Leitung': ['view_artikel', 'view_lagerort', 'change_artikel', 'view_all_aktivitaet'],
        }
        for name, codes in roles.items():
            group, _ = Group.objects.get_or_create(name=name)
            for code in codes:
                group.permissions.add(Permission.objects.get(content_type__app_label='lager', codename=code))
        self.stdout.write(self.style.SUCCESS('Lagerrollen eingerichtet.'))
