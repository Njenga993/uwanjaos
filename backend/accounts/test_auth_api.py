import re

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from urllib.parse import unquote

from accounts.models import Membership, User
from organisations.models import Organisation

BASE = "/_allauth/browser/v1"
SIGNUP = f"{BASE}/auth/signup"
LOGIN = f"{BASE}/auth/login"
SESSION = f"{BASE}/auth/session"
VERIFY = f"{BASE}/auth/email/verify"

PASSWORD = "a-long-test-password-1"


def post_json(client, url, data):
    return client.post(url, data, content_type="application/json")


def verified_user(email="player@example.com", password=PASSWORD):
    user = User.objects.create_user(email=email, password=password)
    EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
    return user


class AuthApiTests(TestCase):
    def setUp(self):
        cache.clear()  # rate-limit counters live in the cache

    def test_signup_requires_email_verification_before_login(self):
        response = post_json(
            self.client, SIGNUP, {"email": "new@example.com", "password": PASSWORD}
        )
        self.assertIn(response.status_code, (200, 401))
        self.assertTrue(User.objects.filter(email="new@example.com").exists())
        self.assertEqual(len(mail.outbox), 1)  # verification email was sent
        self.assertEqual(self.client.get(SESSION).status_code, 401)  # not logged in

        # logging in before verifying must not create a session
        post_json(self.client, LOGIN, {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(self.client.get(SESSION).status_code, 401)

    def test_full_flow_verify_login_me_logout(self):
        post_json(
            self.client, SIGNUP, {"email": "new@example.com", "password": PASSWORD}
        )
        key = unquote(
            re.search(r"/account/verify-email/([^\s/]+)", mail.outbox[0].body).group(1)
        )

        post_json(self.client, VERIFY, {"key": key})
        self.assertTrue(
            EmailAddress.objects.get(email="new@example.com").verified
        )

        post_json(self.client, LOGIN, {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(self.client.get(SESSION).status_code, 200)

        me = self.client.get("/api/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "new@example.com")

        self.client.delete(SESSION)  # logout
        self.assertEqual(self.client.get(SESSION).status_code, 401)
        self.assertIn(self.client.get("/api/me/").status_code, (401, 403))

    def test_wrong_password_is_rejected(self):
        verified_user()
        response = post_json(
            self.client, LOGIN, {"email": "player@example.com", "password": "nope-nope-nope"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(SESSION).status_code, 401)

    def test_weak_password_is_rejected_at_signup(self):
        response = post_json(
            self.client, SIGNUP, {"email": "weak@example.com", "password": "12345"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email="weak@example.com").exists())

    def test_repeated_failed_logins_are_rate_limited(self):
        verified_user()
        codes = []
        for i in range(8):
            response = post_json(
                self.client,
                LOGIN,
                {"email": "player@example.com", "password": f"wrong-password-{i}"},
            )
            codes += [e.get("code") for e in response.json().get("errors", [])]
        self.assertIn("too_many_login_attempts", codes)

        # while locked out, even the correct password must not create a session
        post_json(
            self.client, LOGIN, {"email": "player@example.com", "password": PASSWORD}
        )
        self.assertEqual(self.client.get(SESSION).status_code, 401)

    def test_me_requires_login(self):
        self.assertIn(self.client.get("/api/me/").status_code, (401, 403))

    def test_me_lists_memberships(self):
        user = verified_user()
        org = Organisation.objects.create(
            name="FKF Kenya", slug="fkf-kenya", kind=Organisation.Kind.FEDERATION
        )
        Membership.objects.create(
            user=user, organisation=org, role=Membership.Role.ORG_ADMIN
        )
        self.client.force_login(user)

        data = self.client.get("/api/me/").json()
        self.assertEqual(len(data["memberships"]), 1)
        membership = data["memberships"][0]
        self.assertEqual(membership["role"], "org_admin")
        self.assertEqual(membership["organisation"]["slug"], "fkf-kenya")
        self.assertIsNone(membership["club"])