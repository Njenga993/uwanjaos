from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import User


class UserTests(TestCase):
    def test_email_is_the_login_and_is_stored_lowercase(self):
        User.objects.create_user(
            email="Kelvin@Example.COM", password="a-long-test-password-1"
        )
        user = authenticate(email="kelvin@example.com", password="a-long-test-password-1")
        self.assertIsNotNone(user)
        self.assertEqual(user.email, "kelvin@example.com")

    def test_email_is_unique_regardless_of_case(self):
        User.objects.create_user(email="a@example.com", password="a-long-test-password-1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="A@EXAMPLE.com", password="a-long-test-password-1")

    def test_superuser_flags(self):
        user = User.objects.create_superuser(
            email="root@example.com", password="a-long-test-password-1"
        )
        self.assertTrue(user.is_staff and user.is_superuser)