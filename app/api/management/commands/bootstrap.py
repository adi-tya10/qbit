import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    def handle(self, **options):
        if connection.vendor == "sqlite":
            with connection.cursor() as c:
                c.execute("PRAGMA journal_mode=WAL")
        name = os.getenv("ADMIN_USER", "admin")
        if not User.objects.filter(username=name).exists():
            password = os.environ["ADMIN_PASSWORD"]
            if len(password) < 12:
                raise CommandError("Use at least 12 characters")
            User.objects.create_superuser(name, password=password)
            self.stdout.write("Created admin " + name)
