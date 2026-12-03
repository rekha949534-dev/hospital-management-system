
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the initial software owner if one does not exist."

    def handle(self, *args, **options):
        User = get_user_model()

        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

        if not all([username, email, password]):
            raise CommandError(
                "Owner username, email and password environment "
                "variables are required."
            )

        user = User.objects.filter(username=username).first()

        if user:
            self.stdout.write(
                self.style.WARNING(
                    f"Owner username '{username}' already exists. "
                    "Existing account was not changed."
                )
            )
            return

        user = User(
            username=username,
            email=email,
            role="owner",
            is_staff=True,
            is_superuser=True,
            is_active=True,
            customer=None,
        )
        user.set_password(password)
        user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Software Owner '{username}' created successfully."
            )
        )
