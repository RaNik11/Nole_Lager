from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = (
        "Erstellt und aktualisiert Lagerrollen, "
        "ohne bestehende Gruppenrechte zu entfernen."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        roles = {
            "Lager – Lesen": [
                "view_artikel",
                "view_lagerort",
                "view_projekt",
                "view_lagerbewegung",
            ],

            "Lager – Mitarbeiter": [
                "view_artikel",
                "view_lagerort",
                "change_artikel",
                "view_projekt",
                "view_lagerbewegung",
                "add_lagerbewegung",
            ],

            "Lager – Leitung": [
                "view_artikel",
                "view_lagerort",
                "change_artikel",

                "view_projekt",
                "add_projekt",
                "change_projekt",

                "view_lagerbewegung",
                "add_lagerbewegung",

                "view_all_aktivitaet",
            ],
        }

        for group_name, permission_codes in roles.items():
            group, _ = Group.objects.get_or_create(
                name=group_name
            )

            for code in permission_codes:
                try:
                    permission = Permission.objects.get(
                        content_type__app_label="lager",
                        codename=code,
                    )
                except Permission.DoesNotExist as error:
                    raise RuntimeError(
                        "Berechtigung nicht gefunden: "
                        f"{code}. "
                        "Wurde 'python manage.py migrate' ausgeführt?"
                    ) from error

                group.permissions.add(permission)

        self.stdout.write(
            self.style.SUCCESS(
                "Lagerrollen eingerichtet."
            )
        )