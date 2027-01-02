import gzip
import io
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

GOOD = "uwanjaos-backup-20270102-101500.json.gz"
OLDER = "uwanjaos-backup-20261231-020000.json.gz"


class FakeStorage:
    def __init__(self, files):
        self.files = files

    def listdir(self, folder):
        return [], list(self.files) + ["notes.txt"]

    def open(self, path):
        return io.BytesIO(self.files[path.split("/", 1)[1]])


def run(storage, *args):
    calls = []

    def fake_call(name, *a, **k):
        calls.append((name, a, k))

    with mock.patch("core.management.commands.restore_data.default_storage", storage):
        with mock.patch("core.management.commands.restore_data.call_command", fake_call):
            out = io.StringIO()
            call_command("restore_data", *args, stdout=out)
    return calls, out.getvalue()


class RestoreDataTests(SimpleTestCase):
    def setUp(self):
        self.storage = FakeStorage({GOOD: gzip.compress(b"[]"), OLDER: gzip.compress(b"[]")})

    def test_loads_the_newest_backup_by_default(self):
        calls, _ = run(self.storage)
        self.assertEqual([c[0] for c in calls], ["loaddata"])
        self.assertTrue(calls[0][1][0].endswith(GOOD))

    def test_replace_empties_the_database_first(self):
        calls, _ = run(self.storage, "--replace")
        self.assertEqual([c[0] for c in calls], ["flush", "loaddata"])
        self.assertIs(calls[0][2]["interactive"], False)

    def test_name_picks_a_specific_backup(self):
        calls, _ = run(self.storage, f"--name={OLDER}")
        self.assertTrue(calls[0][1][0].endswith(OLDER))

    def test_list_only_lists_and_changes_nothing(self):
        calls, out = run(self.storage, "--list")
        self.assertEqual(calls, [])
        self.assertIn(GOOD, out)
        self.assertNotIn("notes.txt", out)

    def test_unknown_name_and_empty_bucket_are_errors(self):
        with self.assertRaises(CommandError):
            run(self.storage, "--name=nope.json.gz")
        with self.assertRaises(CommandError):
            run(FakeStorage({}))
