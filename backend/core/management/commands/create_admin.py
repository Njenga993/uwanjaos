"""
Create (or repair) the first administrator on a fresh server.

    python manage.py create_admin --email you@example.com
    ADMIN_PASSWORD=... python manage.py create_admin --email you@example.com

The password is asked for twice, or read from ADMIN_PASSWORD. The account can
log in to /admin/ and to the website straight away: its email is marked as
verified, so no verification email is needed. Running it again for the same
email resets the password and restores admin rights.
"""

import getpass
import os

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction


class Command(BaseCommand):
    help = "Create or reset an administrator account with a verified email."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            raise CommandError("That is not a valid email address.")

        password = os.environ.get("ADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("Password: ")
            if password != getpass.getpass("Password (again): "):
                raise CommandError("The passwords do not match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages))

        User = get_user_model()
        with transaction.atomic():
            user = User.objects.filter(email__iexact=email).first()
            created = user is None
            if created:
                user = User.objects.create_superuser(email=email, password=password)
            else:
                user.is_staff = user.is_superuser = user.is_active = True
                user.set_password(password)
                user.save()
            EmailAddress.objects.filter(user=user).update(primary=False)
            EmailAddress.objects.update_or_create(
                user=user, email=email, defaults={"verified": True, "primary": True}
            )
        self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} administrator {email}."))
