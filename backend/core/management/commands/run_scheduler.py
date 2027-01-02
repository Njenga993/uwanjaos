"""
A tiny scheduler for hosts with no built-in cron (such as Shika Deploy).

    python manage.py run_scheduler

It runs beside the web server and, once a day during the BACKUP_HOUR hour (default 2, in the
site's time zone), saves a backup to the media bucket and keeps the newest
BACKUP_KEEP (default 14). It does nothing without a bucket, because a backup kept
on the container's own disk disappears at the next deploy.

The Dockerfile starts it when RUN_SCHEDULER=True. Run it on ONE instance only.
"""

import os
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone


def backup_due(now, last_run_date, hour):
    """True once per day, only during the `hour` o'clock hour.

    Not "from that hour onward": that would start a backup the moment the app
    boots in the evening, which can exhaust a small server's memory."""
    return now.hour == hour and last_run_date != now.date()


class Command(BaseCommand):
    help = "Run scheduled jobs (nightly backup) in a loop."

    def handle(self, *args, **options):
        hour = int(os.getenv("BACKUP_HOUR", "2"))
        keep = int(os.getenv("BACKUP_KEEP", "14"))
        if not os.getenv("AWS_STORAGE_BUCKET_NAME"):
            self.stdout.write("No media bucket set: the scheduler has nothing to do.")
            return
        self.stdout.write(f"Scheduler started: backup daily from {hour:02d}:00, keep {keep}.")
        last_run = None
        while True:
            now = timezone.localtime()
            if backup_due(now, last_run, hour):
                last_run = now.date()  # set first so a failure does not retry every minute
                try:
                    call_command("backup_data", to_storage=True, keep=keep)
                except Exception as error:
                    self.stderr.write(f"Backup failed: {error}")
            time.sleep(60)
