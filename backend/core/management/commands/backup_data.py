"""
Save a full backup of the site's data. See core/backup.py for what is included.

    python manage.py backup_data                        # into ~/uwanjaos-backups
    python manage.py backup_data --output D:\\backups   # into a folder you choose
    python manage.py backup_data --to-storage           # into the media bucket, under backups/
    python manage.py backup_data --to-storage --keep 14 # ...and delete all but the newest 14

Restore into a freshly migrated, empty database:
    python manage.py migrate
    python manage.py loaddata uwanjaos-backup-YYYYMMDD-HHMMSS.json.gz
"""

from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError

from core.backup import backup_name, build_backup, matching

FOLDER = "backups"


class Command(BaseCommand):
    help = "Save a full backup of the data (gzip JSON), locally or in the media bucket."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="folder for the local file (default: ~/uwanjaos-backups)")
        parser.add_argument("--to-storage", action="store_true", help="save in the media bucket instead of a local folder")
        parser.add_argument("--keep", type=int, default=0, help="keep only the newest N backups in that place (0 = keep all)")

    def handle(self, *args, **options):
        if options["keep"] < 0:
            raise CommandError("--keep cannot be negative.")
        data = build_backup()
        name = backup_name()
        if options["to_storage"]:
            saved = default_storage.save(f"{FOLDER}/{name}", ContentFile(data))
            where = f"media bucket: {saved}"
            self.prune_storage(options["keep"])
        else:
            folder = Path(options["output"] or Path.home() / "uwanjaos-backups").expanduser()
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / name
            target.write_bytes(data)
            where = str(target)
            self.prune_folder(folder, options["keep"])
        self.stdout.write(self.style.SUCCESS(f"Backup saved ({len(data) / 1024:.0f} KB) -> {where}"))
        self.stdout.write("Keep it private: it holds ID numbers, phones and password hashes.")

    def prune_folder(self, folder, keep):
        if not keep:
            return
        for old in matching(p.name for p in folder.iterdir())[:-keep]:
            (folder / old).unlink()
            self.stdout.write(f"Removed old backup {old}")

    def prune_storage(self, keep):
        if not keep:
            return
        _, files = default_storage.listdir(FOLDER)
        for old in matching(files)[:-keep]:
            default_storage.delete(f"{FOLDER}/{old}")
            self.stdout.write(f"Removed old backup {old}")
