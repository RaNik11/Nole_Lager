import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = (
        "Erstellt eine sichere Sicherung der SQLite-Datenbank "
        "und entfernt alte Sicherungen."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            dest="output_dir",
            default=None,
            help="Zielordner für die Sicherungsdatei.",
        )

        parser.add_argument(
            "--keep",
            dest="keep",
            type=int,
            default=30,
            help=(
                "Anzahl der neuesten Sicherungen, "
                "die behalten werden sollen. Standard: 30."
            ),
        )

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError(
                "Diese Sicherung unterstützt derzeit nur SQLite."
            )

        keep = options["keep"]

        if keep < 1:
            raise CommandError(
                "--keep muss mindestens 1 sein."
            )

        output_dir = Path(
            options["output_dir"]
            or settings.BASE_DIR / "backups"
        )

        try:
            output_dir.mkdir(
                parents=True,
                exist_ok=True,
            )
        except OSError as error:
            raise CommandError(
                f"Backup-Ordner konnte nicht erstellt werden: {error}"
            ) from error

        timestamp = datetime.now().strftime(
            "%Y-%m-%d_%H-%M-%S_%f"
        )

        backup_path = (
            output_dir
            / f"lager_backup_{timestamp}.sqlite3"
        )

        connection.ensure_connection()
        source_database = connection.connection

        try:
            with closing(
                sqlite3.connect(backup_path)
            ) as backup_database:
                source_database.backup(
                    backup_database
                )

                integrity_result = backup_database.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

        except (OSError, sqlite3.Error) as error:
            backup_path.unlink(
                missing_ok=True
            )

            raise CommandError(
                f"Datenbanksicherung fehlgeschlagen: {error}"
            ) from error

        if (
            not integrity_result
            or integrity_result[0].lower() != "ok"
        ):
            backup_path.unlink(
                missing_ok=True
            )

            raise CommandError(
                "Die erstellte Sicherungsdatei ist beschädigt."
            )

        deleted_count = self._cleanup_old_backups(
            output_dir=output_dir,
            keep=keep,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Datenbank erfolgreich gesichert: {backup_path}"
            )
        )

        if deleted_count:
            self.stdout.write(
                self.style.SUCCESS(
                    f"{deleted_count} alte Sicherung(en) entfernt."
                )
            )

    @staticmethod
    def _cleanup_old_backups(
        output_dir,
        keep,
    ):
        backup_files = sorted(
            output_dir.glob(
                "lager_backup_*.sqlite3"
            ),
            key=lambda path: (
                path.stat().st_mtime,
                path.name,
            ),
            reverse=True,
        )

        deleted_count = 0

        for old_backup in backup_files[keep:]:
            try:
                old_backup.unlink()
                deleted_count += 1
            except OSError as error:
                raise CommandError(
                    "Alte Sicherung konnte nicht gelöscht werden: "
                    f"{old_backup}: {error}"
                ) from error

        return deleted_count