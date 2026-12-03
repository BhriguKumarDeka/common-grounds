import os
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import User, UserRole


class Command(BaseCommand):
    help = "Creates or updates a Platform SuperAdmin account from CLI options or environment variables."

    def add_arguments(self, parser):
        parser.add_argument("--email", help="SuperAdmin email address (or SUPERADMIN_EMAIL env var)")
        parser.add_argument("--password", help="SuperAdmin password (or SUPERADMIN_PASSWORD env var)")
        parser.add_argument("--name", help="Public display name (or SUPERADMIN_NAME env var)")
        parser.add_argument(
            "--if-env",
            action="store_true",
            help="Exit cleanly with 0 if SUPERADMIN_EMAIL/SUPERADMIN_PASSWORD are not configured.",
        )

    def handle(self, *args, **options):
        email = (options.get("email") or os.environ.get("SUPERADMIN_EMAIL") or "").strip().lower()
        password = options.get("password") or os.environ.get("SUPERADMIN_PASSWORD") or ""
        display_name = (
            options.get("name") or os.environ.get("SUPERADMIN_NAME") or "Platform SuperAdmin"
        ).strip()

        if not email or not password:
            if options.get("if_env"):
                self.stdout.write("Skipping bootstrap_superadmin: SUPERADMIN_EMAIL/PASSWORD not set.")
                return
            raise CommandError("Provide --email and --password (or set SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD).")

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "display_name": display_name,
                "is_superuser": True,
                "is_staff": True,
                "is_moderator": True,
                "is_active": True,
            },
        )
        if not created:
            if display_name and not user.display_name:
                user.display_name = display_name
            user.is_superuser = True
            user.is_staff = True
            user.is_moderator = True
            user.is_active = True

        user.set_password(password)
        user.save()
        UserRole.objects.get_or_create(user=user, role=UserRole.Role.ADMIN)
        verb = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{verb} SuperAdmin account: {user.email}"))
