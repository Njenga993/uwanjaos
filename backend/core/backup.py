"""
Full data backups.

A backup is every row the site needs (clubs, players, fixtures, events,
payments, users, news...) as gzip-compressed JSON. It is NOT the uploaded
files (crests and player photos): those already live in the media bucket.

    python manage.py backup_data                 # saves a file in ~/uwanjaos-backups
    python manage.py backup_data --to-storage    # saves it in the media bucket under backups/
    python manage.py loaddata <file>.json.gz     # restore, into a freshly migrated database

A backup holds private data (ID numbers, phone numbers, password hashes). Keep
it private: never commit it, never share the link.
"""

import gzip
import io
import logging
from datetime import datetime

from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.http import FileResponse
from django.views.decorators.http import require_POST

log = logging.getLogger(__name__)

PREFIX = "uwanjaos-backup-"
SUFFIX = ".json.gz"

# Rebuilt automatically, or useless after a restore.
SKIP_MODELS = [
    "contenttypes",
    "auth.permission",
    "sessions",
    "admin.logentry",
    "account.emailconfirmation",
    "usersessions",
]


def backup_name(now=None):
    return f"{PREFIX}{(now or datetime.now()).strftime('%Y%m%d-%H%M%S')}{SUFFIX}"


def _installed(label):
    app = label.split(".")[0]
    return any(config.label == app for config in apps.get_app_configs())


def build_backup():
    """The whole backup as gzip bytes."""
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", compresslevel=6) as gz:
        text = io.TextIOWrapper(gz, encoding="utf-8")
        call_command(
            "dumpdata",
            exclude=[label for label in SKIP_MODELS if _installed(label)],
            stdout=text,
            verbosity=0,
        )
        text.flush()
        text.detach()
    return buffer.getvalue()


def matching(names):
    return sorted(n for n in names if n.startswith(PREFIX) and n.endswith(SUFFIX))


@require_POST
def backup_download(request):
    """Superusers only: download a backup from the admin header."""
    user = request.user
    if not (user.is_authenticated and user.is_active and user.is_superuser):
        raise PermissionDenied
    log.info("Backup downloaded by %s", user.email)
    response = FileResponse(io.BytesIO(build_backup()), as_attachment=True, filename=backup_name())
    response["Cache-Control"] = "no-store"
    return response
