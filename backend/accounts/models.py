import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models

from common.roles import ROLES


class UserManager(BaseUserManager):
    def create_user(self, email, name, role, password, **extra):
        email = email.strip().lower()
        user = self.model(email=email, name=name, role=role, **extra)
        user.set_password(password)
        user.save()
        return user


class User(AbstractBaseUser):
    """Staff account. Only a superadmin can create one; there is no public sign-up and no client account."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=20, choices=[(r, r) for r in ROLES], default='staff')
    title = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    must_change_password = models.BooleanField(default=True)
    token_version = models.PositiveIntegerField(default=1)
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name', 'role']
    objects = UserManager()
    last_login = None  # superseded by last_login_at

    class Meta:
        ordering = ['name']
        constraints = [models.CheckConstraint(condition=models.Q(role__in=ROLES), name='user_role_valid')]
