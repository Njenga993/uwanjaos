import datetime
import io
import json
import urllib.error
from unittest import mock

from django.core.mail import EmailMultiAlternatives
from django.core import mail
from django.test import SimpleTestCase, override_settings

from core.brevo_email import BrevoAPIEmailBackend
from core.management.commands.run_scheduler import backup_due


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return b"{}"


class BrevoBackendTests(SimpleTestCase):
    def message(self):
        msg = EmailMultiAlternatives(
            "Confirm your email",
            "plain body",
            "UwanjaOS <no-reply@example.com>",
            ["Jane <jane@example.com>"],
        )
        msg.attach_alternative("<p>html body</p>", "text/html")
        return msg

    def test_payload_has_sender_recipient_and_both_bodies(self):
        data = BrevoAPIEmailBackend.payload(self.message())
        self.assertEqual(data["sender"], {"name": "UwanjaOS", "email": "no-reply@example.com"})
        self.assertEqual(data["to"], [{"name": "Jane", "email": "jane@example.com"}])
        self.assertEqual(data["subject"], "Confirm your email")
        self.assertEqual(data["textContent"], "plain body")
        self.assertEqual(data["htmlContent"], "<p>html body</p>")

    def test_posts_to_brevo_with_the_api_key(self):
        backend = BrevoAPIEmailBackend(api_key="KEY")
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse()) as opened:
            sent = backend.send_messages([self.message()])
        self.assertEqual(sent, 1)
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(request.get_header("Api-key"), "KEY")
        self.assertEqual(json.loads(request.data)["to"][0]["email"], "jane@example.com")

    def error(self):
        return urllib.error.HTTPError(
            "https://api.brevo.com", 401, "Unauthorized", {}, io.BytesIO(b'{"message":"bad key"}')
        )

    def test_api_error_is_raised_with_brevos_reason(self):
        backend = BrevoAPIEmailBackend(api_key="KEY")
        with mock.patch("urllib.request.urlopen", side_effect=self.error()):
            with self.assertRaisesMessage(RuntimeError, "401"):
                backend.send_messages([self.message()])

    def test_fail_silently_returns_zero(self):
        backend = BrevoAPIEmailBackend(api_key="KEY", fail_silently=True)
        with mock.patch("urllib.request.urlopen", side_effect=self.error()):
            self.assertEqual(backend.send_messages([self.message()]), 0)

    def test_html_only_message(self):
        msg = EmailMultiAlternatives("Hi", "<b>x</b>", "a@example.com", ["b@example.com"])
        msg.content_subtype = "html"
        data = BrevoAPIEmailBackend.payload(msg)
        self.assertEqual(data["htmlContent"], "<b>x</b>")
        self.assertNotIn("textContent", data)


MAILERS = {
    "default": {
        "BACKEND": "core.brevo_email.BrevoAPIEmailBackend",
        "OPTIONS": {"api_key": "KEY"},
    }
}


class ThroughDjangoMailTests(SimpleTestCase):
    """The route allauth takes: settings.MAILERS -> mail.get_connection()."""

    @override_settings(MAILERS=MAILERS)
    def test_connection_is_built_from_settings(self):
        connection = mail.get_connection(fail_silently=False)
        self.assertIsInstance(connection, BrevoAPIEmailBackend)
        self.assertEqual(connection.api_key, "KEY")

    @override_settings(MAILERS=MAILERS)
    def test_message_send_reaches_brevo(self):
        msg = EmailMultiAlternatives("Hi", "text", "a@example.com", ["b@example.com"])
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse()) as opened:
            self.assertEqual(msg.send(), 1)
        self.assertEqual(opened.call_count, 1)


class SchedulerTests(SimpleTestCase):
    def test_backup_runs_once_per_day_in_its_hour(self):
        day = datetime.date(2027, 1, 2)
        at = lambda h: datetime.datetime(2027, 1, 2, h, 5)
        self.assertFalse(backup_due(at(1), None, 2))
        self.assertTrue(backup_due(at(2), None, 2))
        self.assertFalse(backup_due(at(14), datetime.date(2027, 1, 1), 2))  # never at boot time
        self.assertFalse(backup_due(at(2), day, 2))  # already ran today
        self.assertTrue(backup_due(at(2), datetime.date(2027, 1, 1), 2))
