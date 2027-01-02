"""
Restore a backup that is stored in the media bucket under backups/.

For hosts where you cannot upload a file to the server: put the backup file in the
bucket (Cloudflare dashboard -> R2 -> your bucket -> backups/ -> Upload), then:

    python manage.py restore_data --list
    python manage.py restore_data --replace                  # newest backup
    python manage.py restore_data --replace --name uwanjaos-backup-20270102-101500.json.gz

--replace first EMPTIES the database (users, clubs, everything), then loads the
backup, so the result is exactly the backup. Use it on a fresh site. Without
--replace the backup is loaded over whatever is there, which can clash with
existing rows.

Delete the file from the bucket when you are done: it holds ID numbers, phones and
password hashes.
"""

import tempfile
from pathlib import Path

from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from core.backup import matching

FOLDER = "backups"


class Command(BaseCommand):
    help = "Restore a backup file from the media bucket (backups/ folder)."

    def add_arguments(self, parser):
        parser.add_argument("--name", help="backup file name (default: the newest one)")
        parser.add_argument("--list", action="store_true", help="only list the backups found")
        parser.add_argument(
            "--replace",
            action="store_true",
            help="empty the database first, so it ends up exactly like the backup",
        )

    def handle(self, *args, **options):
        _, files = default_storage.listdir(FOLDER)
        names = matching(files)
        if options["list"]:
            for name in names:
                self.stdout.write(name)
            if not names:
                self.stdout.write("No backups found in the bucket under backups/.")
            return
        if not names:
            raise CommandError("No backups found in the bucket under backups/.")
        name = options["name"] or names[-1]
        if name not in names:
            raise CommandError(f"{name!r} is not in backups/. Found: {', '.join(names)}")

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / name  # the .json.gz ending tells loaddata it is gzipped
            with default_storage.open(f"{FOLDER}/{name}") as source:
                target.write_bytes(source.read())
            self.stdout.write(f"Restoring {name} ({target.stat().st_size / 1024:.0f} KB)...")
            if options["replace"]:
                call_command("flush", interactive=False, verbosity=0)
                self.stdout.write("Database emptied.")
            call_command("loaddata", str(target))
        self.stdout.write(self.style.SUCCESS("Restore finished. Delete the file from the bucket now."))
