import json
import os
import subprocess
import sys
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

BACKEND = Path(settings.BASE_DIR)


def load_settings(**env):
    """Import config.settings in a fresh process with the given environment."""
    clean = {k: v for k, v in os.environ.items() if k not in (
        "SECRET_KEY", "DEBUG", "DATABASE_URL", "USE_POSTGRES", "RAILWAY_PUBLIC_DOMAIN", "ALLOWED_HOSTS",
        "AWS_STORAGE_BUCKET_NAME", "EMAIL_HOST", "NUM_PROXIES", "FRONTEND_URL", "CSRF_TRUSTED_ORIGINS")}
    # Set explicitly so a developer's own backend/.env cannot change the outcome.
    # Switched off (blank, not just missing) because a developer's own .env may set them.
    for name in ("DATABASE_URL", "EMAIL_HOST", "AWS_STORAGE_BUCKET_NAME", "NUM_PROXIES", "RAILWAY_PUBLIC_DOMAIN"):
        clean[name] = ""
    clean.update({"USE_POSTGRES": "False", "DEBUG": "True", **env})
    code = (
        "import json, django, os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings';"
        "from django.conf import settings;"
        "print(json.dumps({'hosts': settings.ALLOWED_HOSTS, 'csrf': settings.CSRF_TRUSTED_ORIGINS,"
        "'frontend': settings.FRONTEND_URL, 'db': settings.DATABASES['default']['ENGINE'],"
        "'storage': settings.STORAGES['default']['BACKEND'], 'ssl': getattr(settings, 'SECURE_SSL_REDIRECT', None),"
        "'mw': settings.MIDDLEWARE, 'mailer': settings.MAILERS['default']['BACKEND'],"
        "'proxies': settings.REST_FRAMEWORK.get('NUM_PROXIES'), 'cookie': settings.SESSION_COOKIE_SECURE,"
        "'logroot': getattr(settings, 'LOGGING', {}).get('root'),"
        "'s3timeouts': settings.STORAGES['default'].get('OPTIONS', {}).get('client_config') is not None}))"
    )
    return subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(BACKEND)!r}); exec({code!r})"],
                          capture_output=True, text=True, env=clean, cwd=tempfile.gettempdir())


class ProductionSettingsTests(TestCase):
    PROD = {"DEBUG": "False", "SECRET_KEY": "x" * 60}

    def test_a_server_refuses_to_start_with_the_development_secret_key(self):
        result = load_settings(DEBUG="False", SECRET_KEY="django-insecure-dev-only-key-change-me")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr)

    def test_development_defaults_stay_unchanged(self):
        import json
        result = load_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("sqlite3", data["db"])
        self.assertNotIn("whitenoise.middleware.WhiteNoiseMiddleware", data["mw"])
        self.assertIn("FileSystemStorage", data["storage"])
        self.assertIn("console", data["mailer"])
        self.assertFalse(data["cookie"])

    def test_railway_settings_come_from_the_environment(self):
        import json
        result = load_settings(**self.PROD, RAILWAY_PUBLIC_DOMAIN="uwanjaos.up.railway.app",
                               DATABASE_URL="postgres://u:p@db.example.com:5432/app",
                               AWS_STORAGE_BUCKET_NAME="bucket", EMAIL_HOST="smtp.example.com",
                               ALLOWED_HOSTS="uwanjaos.co.ke, www.uwanjaos.co.ke", NUM_PROXIES="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("uwanjaos.up.railway.app", data["hosts"])
        self.assertIn("www.uwanjaos.co.ke", data["hosts"])
        self.assertEqual(data["frontend"], "https://uwanjaos.up.railway.app")
        self.assertIn("https://uwanjaos.up.railway.app", data["csrf"])
        self.assertIn("postgresql", data["db"])
        self.assertIn("S3Storage", data["storage"])
        self.assertIn("smtp", data["mailer"])
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", data["mw"])
        self.assertTrue(data["ssl"])
        self.assertTrue(data["cookie"])
        self.assertEqual(data["proxies"], 1)

    def test_ssl_redirect_can_be_switched_off(self):
        import json
        result = load_settings(**self.PROD, SECURE_SSL_REDIRECT="False")
        self.assertFalse(json.loads(result.stdout)["ssl"])

    def test_server_errors_are_logged_and_storage_calls_time_out(self):
        prod = {**self.PROD, "AWS_STORAGE_BUCKET_NAME": "bucket", "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s",
                "AWS_S3_ENDPOINT_URL": "https://example.r2.cloudflarestorage.com"}
        data = json.loads(load_settings(**prod).stdout)
        self.assertEqual(data["logroot"]["handlers"], ["console"])
        self.assertTrue(data["s3timeouts"])
        # Development keeps Django's own logging.
        dev = json.loads(load_settings().stdout)
        self.assertIsNone(dev["logroot"])


class SpaTests(TestCase):
    def test_pages_fall_back_to_index_html_but_the_api_does_not(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "index.html").write_text("<html>UwanjaOS app</html>", encoding="utf-8")
            from config import spa
            from django.test import RequestFactory
            with override_settings(FRONTEND_DIST=Path(folder)):
                response = spa.spa_index(RequestFactory().get("/competitions/7/results"))
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"UwanjaOS app", response.content)
                self.assertEqual(response["Cache-Control"], "no-cache")

    def test_site_address_placeholder_becomes_the_real_address(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "index.html").write_text(
                '<meta property="og:image" content="__SITE_URL__og-image.png">', encoding="utf-8"
            )
            from config import spa
            from django.test import RequestFactory
            with override_settings(FRONTEND_DIST=Path(folder)):
                response = spa.spa_index(RequestFactory().get("/news"))
        self.assertIn(b'content="http://testserver/og-image.png"', response.content)
        self.assertNotIn(b"__SITE_URL__", response.content)

    def test_missing_build_is_a_404_not_a_crash(self):
        from config import spa
        from django.http import Http404
        from django.test import RequestFactory
        with override_settings(FRONTEND_DIST=Path("/nonexistent")):
            with self.assertRaises(Http404):
                spa.spa_index(RequestFactory().get("/"))

    def test_the_catch_all_pattern_leaves_django_paths_alone(self):
        import re
        pattern = re.compile(r"^(?!api/|_allauth/|admin/|static/|media/).*$")
        for ok in ("", "competitions/7/results", "portal/team/1", "players/3"):
            self.assertTrue(pattern.match(ok), ok)
        for taken in ("api/news/", "_allauth/browser/v1/auth/session", "admin/login/", "static/x.css", "media/a.png"):
            self.assertFalse(pattern.match(taken), taken)


class CreateAdminTests(TestCase):
    def run_command(self, email="boss@example.com", password="a-very-long-passphrase-1", **kw):
        out = StringIO()
        with mock.patch.dict(os.environ, {"ADMIN_PASSWORD": password}):
            call_command("create_admin", email=email, stdout=out, **kw)
        return out.getvalue()

    def test_creates_a_verified_superuser_who_can_log_in(self):
        self.assertIn("Created", self.run_command("Boss@Example.com"))
        user = get_user_model().objects.get(email="boss@example.com")
        self.assertTrue(user.is_staff and user.is_superuser)
        self.assertTrue(user.check_password("a-very-long-passphrase-1"))
        address = EmailAddress.objects.get(user=user)
        self.assertTrue(address.verified and address.primary)

    def test_running_it_again_resets_the_password_and_rights(self):
        self.run_command()
        user = get_user_model().objects.get(email="boss@example.com")
        user.is_staff = user.is_superuser = False
        user.save()
        self.assertIn("Updated", self.run_command(password="another-long-passphrase-2"))
        user.refresh_from_db()
        self.assertTrue(user.is_staff and user.is_superuser)
        self.assertTrue(user.check_password("another-long-passphrase-2"))
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(EmailAddress.objects.filter(user=user).count(), 1)

    def test_weak_password_and_bad_email_are_refused(self):
        with self.assertRaises(CommandError):
            self.run_command(password="12345678")
        with self.assertRaises(CommandError):
            self.run_command(email="not-an-email")
        self.assertFalse(get_user_model().objects.exists())


class SignupEmailTests(TestCase):
    def test_account_emails_carry_the_uwanjaos_name(self):
        from allauth.account.adapter import get_adapter
        self.assertEqual(get_adapter().format_email_subject("Please confirm your email"),
                         "UwanjaOS: Please confirm your email")

    def test_confirmation_email_names_uwanjaos_not_the_server_address(self):
        from allauth.account.models import EmailAddress
        from django.core import mail
        user = get_user_model().objects.create_user(email="new@example.com", password="Str0ng-pass-123")
        email = EmailAddress.objects.create(user=user, email="new@example.com", verified=False, primary=True)
        with override_settings(ALLOWED_HOSTS=["testserver", "localhost"]):
            from allauth.core import context
            from django.test import RequestFactory
            request = RequestFactory().get("/", HTTP_HOST="localhost:8000")
            request.user = user
            with context.request_context(request):
                email.send_confirmation(request, signup=True)
        body = mail.outbox[-1].body
        self.assertIn("Hello from UwanjaOS!", body)
        self.assertIn("Thank you for using UwanjaOS!", body)
        self.assertIn("create an account on UwanjaOS", body)
        self.assertNotIn("localhost:8000!", body)
        self.assertNotIn("localhost:8000.", body)
        self.assertEqual(mail.outbox[-1].subject, "UwanjaOS: Please Confirm Your Email Address")


class SearchEngineFileTests(TestCase):
    def get(self, view, path):
        from django.test import RequestFactory
        return view(RequestFactory().get(path))

    def test_robots_txt_hides_private_areas_and_points_to_the_sitemap(self):
        from config import seo
        response = self.get(seo.robots_txt, "/robots.txt")
        text = response.content.decode()
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertIn("Allow: /\n", text)
        for path in ("/admin/", "/api/", "/_allauth/", "/portal/", "/account/"):
            self.assertIn(f"Disallow: {path}\n", text)
        self.assertTrue(text.endswith("Sitemap: http://testserver/sitemap.xml\n"))

    def test_sitemap_is_valid_xml_listing_the_public_pages(self):
        from xml.etree import ElementTree
        from config import seo
        response = self.get(seo.sitemap_xml, "/sitemap.xml")
        self.assertEqual(response["Content-Type"], "application/xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text for e in ElementTree.fromstring(response.content).findall("s:url/s:loc", ns)]
        self.assertIn("http://testserver/", locs)
        self.assertIn("http://testserver/news", locs)
        self.assertIn("http://testserver/privacy", locs)
        self.assertFalse([loc for loc in locs if "portal" in loc or "admin" in loc or "account" in loc])

    def test_the_urls_are_served_ahead_of_the_catch_all(self):
        from django.urls import resolve
        self.assertEqual(resolve("/robots.txt").func.__name__, "robots_txt")
        self.assertEqual(resolve("/sitemap.xml").func.__name__, "sitemap_xml")


class AdminBrandingTests(TestCase):
    def test_login_page_wears_the_uwanjaos_branding(self):
        page = self.client.get("/admin/login/").content.decode()
        self.assertIn("Uwanja<b>OS</b>", page)
        self.assertIn("core/admin.css", page)
        self.assertIn("UwanjaOS admin", page)  # browser tab title
        self.assertNotIn("Django administration", page)

    def test_signed_in_admin_says_manage_uwanjaos(self):
        boss = get_user_model().objects.create_superuser("boss@example.com", "a-very-long-passphrase-1")
        self.client.force_login(boss)
        page = self.client.get("/admin/").content.decode()
        self.assertIn("Manage UwanjaOS", page)
        self.assertIn("Uwanja<b>OS</b>", page)

    def test_the_stylesheet_ships_and_is_safe_for_production_static_storage(self):
        from django.contrib.staticfiles import finders
        path = finders.find("core/admin.css")
        self.assertIsNotNone(path)
        css = Path(path).read_text(encoding="utf-8")
        self.assertIn("--header-bg: #0f4c3a", css)
        # The manifest storage rewrites url(...) and fails if a target is missing.
        self.assertNotIn("url(", css)

    def test_theme_default_runs_before_djangos_own_theme_script(self):
        page = self.client.get("/admin/login/").content.decode()
        ours = page.index('localStorage.getItem("theme")')
        self.assertLess(ours, page.index("admin/js/theme.js"))
