import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.password_policy import check_password


class Command(BaseCommand):
    help = 'Create the first Super Admin from LLA_BOOTSTRAP_ADMIN_* environment variables (only when no users exist).'

    def handle(self, *args, **opts):
        if User.objects.exists():
            self.stdout.write('Users already exist; nothing to do.')
            return
        email, pw = settings.BOOTSTRAP_ADMIN_EMAIL.strip().lower(), settings.BOOTSTRAP_ADMIN_PASSWORD
        if not email or not pw:
            raise CommandError('Set LLA_BOOTSTRAP_ADMIN_EMAIL and LLA_BOOTSTRAP_ADMIN_PASSWORD to create the first Super Admin.')
        try:
            check_password(pw, email)
        except Exception as e:  # ApiError carries the policy text
            raise CommandError(f'Bootstrap password rejected: {getattr(e, "fields", e)}')
        User.objects.create_user(email=email, name=settings.BOOTSTRAP_ADMIN_NAME, role='superadmin', password=pw, must_change_password=True)
        self.stdout.write(self.style.SUCCESS(f'Super Admin {email} created. Change the password at first sign-in.'))
