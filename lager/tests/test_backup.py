import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TransactionTestCase

from lager.models import Lagerort


class BackupDatabaseCommandTests(TransactionTestCase):
    def test_backup_file_is_created(self):
        with TemporaryDirectory() as temporary_directory:
            call_command(
                "backup_database",
                output_dir=temporary_directory,
                verbosity=0,
            )

            backup_files = list(
                Path(temporary_directory).glob(
                    "lager_backup_*.sqlite3"
                )
            )

            self.assertEqual(
                len(backup_files),
                1,
            )

            self.assertTrue(
                backup_files[0].is_file()
            )

            self.assertGreater(
                backup_files[0].stat().st_size,
                0,
            )

    def test_backup_contains_current_data(self):
        Lagerort.objects.create(
            name="Testlager",
            beschreibung="Test für Datensicherung",
        )

        with TemporaryDirectory() as temporary_directory:
            call_command(
                "backup_database",
                output_dir=temporary_directory,
                verbosity=0,
            )

            backup_files = list(
                Path(temporary_directory).glob(
                    "lager_backup_*.sqlite3"
                )
            )

            self.assertEqual(
                len(backup_files),
                1,
            )

            with closing(
                sqlite3.connect(
                    backup_files[0]
                )
            ) as database:
                result = database.execute(
                    """
                    SELECT COUNT(*)
                    FROM lager_lagerort
                    WHERE name = ?
                    """,
                    ("Testlager",),
                ).fetchone()

            self.assertEqual(
                result[0],
                1,
            )

    def test_backup_integrity_is_ok(self):
        with TemporaryDirectory() as temporary_directory:
            call_command(
                "backup_database",
                output_dir=temporary_directory,
                verbosity=0,
            )

            backup_files = list(
                Path(temporary_directory).glob(
                    "lager_backup_*.sqlite3"
                )
            )

            self.assertEqual(
                len(backup_files),
                1,
            )

            with closing(
                sqlite3.connect(
                    backup_files[0]
                )
            ) as database:
                result = database.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

            self.assertIsNotNone(result)

            self.assertEqual(
                result[0].lower(),
                "ok",
            )

    def test_old_backups_are_removed(self):
        with TemporaryDirectory() as temporary_directory:
            output_dir = Path(
                temporary_directory
            )

            for index in range(5):
                backup_file = (
                    output_dir
                    / (
                        "lager_backup_"
                        f"2026-09-20_10-00-0{index}_000000.sqlite3"
                    )
                )

                backup_file.write_bytes(
                    b"old backup"
                )

                timestamp = 1_700_000_000 + index

                os.utime(
                    backup_file,
                    (
                        timestamp,
                        timestamp,
                    ),
                )

            call_command(
                "backup_database",
                output_dir=temporary_directory,
                keep=3,
                verbosity=0,
            )

            backup_files = list(
                output_dir.glob(
                    "lager_backup_*.sqlite3"
                )
            )

            self.assertEqual(
                len(backup_files),
                3,
            )

    def test_keep_one_only_keeps_latest_backup(self):
        with TemporaryDirectory() as temporary_directory:
            call_command(
                "backup_database",
                output_dir=temporary_directory,
                keep=1,
                verbosity=0,
            )

            call_command(
                "backup_database",
                output_dir=temporary_directory,
                keep=1,
                verbosity=0,
            )

            backup_files = list(
                Path(temporary_directory).glob(
                    "lager_backup_*.sqlite3"
                )
            )

            self.assertEqual(
                len(backup_files),
                1,
            )

    def test_keep_must_be_at_least_one(self):
        with TemporaryDirectory() as temporary_directory:
            with self.assertRaises(
                CommandError
            ):
                call_command(
                    "backup_database",
                    output_dir=temporary_directory,
                    keep=0,
                    verbosity=0,
                )