from django.conf import settings
from django.core.management.base import BaseCommand

from accounts.models import User


class Command(BaseCommand):
    help = "Create the super admin from SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD. Never changes an existing account."

    def handle(self, *args, **options):
        email = settings.SUPERADMIN_EMAIL.strip().lower()
        if not email or not settings.SUPERADMIN_PASSWORD:
            self.stdout.write("SUPERADMIN_EMAIL or SUPERADMIN_PASSWORD is empty: nothing created.")
            return
        if User.objects.filter(username=email).exists():
            self.stdout.write("Super admin already exists.")
            return
        User.objects.create_user(
            username=email, email=email, password=settings.SUPERADMIN_PASSWORD,
            role=User.Role.SUPERADMIN, must_change_password=not settings.DEBUG,
        )
        self.stdout.write("Super admin created.")
