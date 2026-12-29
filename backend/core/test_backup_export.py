import csv
import gzip
import io
import json
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, TransactionTestCase, override_settings

from clubs.models import Club, Player, Team
from content.models import NewsPost
from core.backup import backup_name, build_backup
from core.csv_export import safe_cell
from matches.models import Fixture, MatchEvent

User = get_user_model()
MEMORY = {
    "default": {"BACKEND": "django.core.files.storage.memory.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def demo():
    call_command("seed_demo", "--allow-production", stdout=StringIO())


def rows(data):
    return json.loads(gzip.decompress(data).decode("utf-8"))


@override_settings(STORAGES=MEMORY)
class BackupFileTests(TestCase):
    def test_backup_is_gzip_json_with_the_data_and_without_rebuildable_tables(self):
        demo()
        user = User.objects.create_user(email="a@example.com", password="pw-12345-xyz")
        LogEntry.objects.create(
            user=user, content_type=ContentType.objects.get_for_model(Club),
            object_id="1", object_repr="x", action_flag=1,
        )
        models = {r["model"] for r in rows(build_backup())}
        for expected in ("clubs.club", "clubs.player", "matches.fixture", "matches.matchevent",
                         "payments.payment", "content.newspost", "accounts.user"):
            self.assertIn(expected, models)
        for skipped in ("contenttypes.contenttype", "auth.permission", "sessions.session", "admin.logentry"):
            self.assertNotIn(skipped, models)

    def test_names_sort_oldest_first(self):
        from datetime import datetime
        self.assertLess(backup_name(datetime(2026, 1, 1)), backup_name(datetime(2026, 1, 2)))

    def test_command_writes_a_local_file_and_prunes_old_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            for day in (1, 2, 3):
                (Path(tmp) / f"uwanjaos-backup-2020010{day}-000000.json.gz").write_bytes(b"x")
            (Path(tmp) / "notes.txt").write_text("mine")
            call_command("backup_data", "--output", tmp, "--keep", "2", stdout=StringIO())
            left = sorted(p.name for p in Path(tmp).iterdir())
            self.assertEqual(len(left), 3)  # notes + 2 newest backups
            self.assertIn("notes.txt", left)
            self.assertNotIn("uwanjaos-backup-20200101-000000.json.gz", left)
            self.assertNotIn("uwanjaos-backup-20200102-000000.json.gz", left)

    def test_command_can_save_into_the_media_bucket_and_prune(self):
        for day in (1, 2, 3):
            default_storage.save(f"backups/uwanjaos-backup-2020010{day}-000000.json.gz", io.BytesIO(b"x"))
        call_command("backup_data", "--to-storage", "--keep", "2", stdout=StringIO())
        _, files = default_storage.listdir("backups")
        self.assertEqual(len(files), 2)
        self.assertNotIn("uwanjaos-backup-20200101-000000.json.gz", files)
        self.assertIn("uwanjaos-backup-20200103-000000.json.gz", files)  # the newer fake one stays
        newest = sorted(files)[-1]  # ...next to the real backup just made
        with default_storage.open(f"backups/{newest}") as stored:
            self.assertIsInstance(rows(stored.read()), list)

    def test_negative_keep_is_refused(self):
        with self.assertRaises(CommandError):
            call_command("backup_data", "--keep", "-1", stdout=StringIO())


@override_settings(STORAGES=MEMORY)
class RestoreTests(TransactionTestCase):
    def test_wipe_and_restore_brings_everything_back(self):
        demo()
        before = {m: m.objects.count() for m in (Club, Player, Team, Fixture, MatchEvent, NewsPost)}
        a_player = Player.objects.order_by("id").first()
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / backup_name()
            file.write_bytes(build_backup())
            call_command("flush", "--no-input", verbosity=0)
            self.assertEqual(Club.objects.count(), 0)
            call_command("loaddata", str(file), verbosity=0)
        self.assertEqual({m: m.objects.count() for m in before}, before)
        restored = Player.objects.get(pk=a_player.pk)
        self.assertEqual((restored.id_number, restored.photo.name), (a_player.id_number, a_player.photo.name))
        for fixture in Fixture.objects.filter(status="played"):
            goals = fixture.events.filter(kind="goal").count()
            self.assertEqual(goals, fixture.home_goals + fixture.away_goals)


@override_settings(STORAGES=MEMORY)
class BackupButtonTests(TestCase):
    def setUp(self):
        self.url = "/admin/backup/"
        self.super = User.objects.create_superuser(email="root@example.com", password="pw-12345-xyz")
        self.staff = User.objects.create_user(email="staff@example.com", password="pw-12345-xyz", is_staff=True)

    def test_superuser_downloads_a_backup(self):
        self.client.force_login(self.super)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertTrue(any(r["model"] == "accounts.user" for r in rows(b"".join(response.streaming_content))))

    def test_everyone_else_is_refused(self):
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(self.url).status_code, 403)

    def test_a_link_cannot_trigger_it(self):
        self.client.force_login(self.super)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_the_admin_header_shows_the_button_only_to_superusers(self):
        self.client.force_login(self.super)
        self.assertContains(self.client.get("/admin/"), "Download backup")
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get("/admin/"), "Download backup")


@override_settings(STORAGES=MEMORY)
class CsvExportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email="root@example.com", password="pw-12345-xyz")
        self.client.force_login(self.admin)

    def export(self, name, ids):
        response = self.client.post(
            f"/admin/{name}/changelist/".replace("/changelist/", "/"),
            {"action": "export_csv", "_selected_action": ids},
        )
        self.assertEqual(response.status_code, 200, response.content[:200])
        self.assertIn("text/csv", response["Content-Type"])
        text = response.content.decode("utf-8")
        self.assertTrue(text.startswith("\ufeff"))
        return list(csv.reader(StringIO(text.lstrip("\ufeff"))))

    def test_clubs_players_fixtures_and_payments_export(self):
        demo()
        club = Club.objects.filter(county="Demo County").first()
        out = self.export("clubs/club", [club.id])
        self.assertEqual(out[0], ["name", "county", "home venue", "is verified"])
        self.assertEqual(out[1], [club.name, "Demo County", club.home_venue, "yes"])

        player = Player.objects.filter(club=club).first()
        out = self.export("clubs/player", [player.id])
        self.assertEqual(out[1][:3], [player.first_name, player.last_name, club.name])
        self.assertIn(player.id_number, out[1])

        fixture = Fixture.objects.filter(status="played").first()
        out = self.export("matches/fixture", [fixture.id])
        self.assertEqual(out[1][4], fixture.home_team.club.name)
        self.assertEqual(out[1][5], str(fixture.home_goals))

        from payments.models import Payment
        payment = Payment.objects.first()
        out = self.export("payments/payment", [payment.id])
        self.assertEqual(out[1][4], "paid")

        team = Team.objects.first()
        self.assertEqual(self.export("clubs/team", [team.id])[1][0], team.club.name)

    def test_spreadsheet_formulas_are_neutralised(self):
        club = Club.objects.create(name="=HYPERLINK(1)", county="X")
        self.assertEqual(self.export("clubs/club", [club.id])[1][0], "'=HYPERLINK(1)")
        for risky in ("=1+1", "+1", "-1", "@SUM(A1)"):
            self.assertTrue(safe_cell(risky).startswith("'"))
        self.assertEqual(safe_cell("Gilgil"), "Gilgil")
        self.assertEqual(safe_cell(None), "")
        self.assertEqual(safe_cell(0), "0")

    def test_the_action_is_listed_and_needs_login(self):
        self.client.logout()
        response = self.client.post("/admin/clubs/club/", {"action": "export_csv", "_selected_action": [1]})
        self.assertEqual(response.status_code, 302)
