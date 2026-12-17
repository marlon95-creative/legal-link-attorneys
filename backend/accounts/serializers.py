from rest_framework import serializers

from common.permissions import perms_of
from common.roles import ROLES


def user_json(u, viewer=None, own=False):
    """What a person may learn about an account.
    * superadmin viewing anyone: everything, including the role.
    * a staff member viewing the directory: name, title, email, phone. Never roles or permissions.
    * `own=True` (the signed-in person's own record): adds the flags the app needs. `admin` only says whether the admin
      screens should be offered; the server enforces every permission regardless."""
    d = {'id': str(u.id), 'name': u.name, 'email': u.email, 'title': u.title, 'phone': u.phone, 'active': u.is_active}
    admin_view = viewer is not None and viewer.role == 'superadmin'
    if admin_view:
        d.update({'role': u.role, 'mustChangePassword': u.must_change_password,
                  'lastLoginAt': u.last_login_at.isoformat() if u.last_login_at else None, 'createdAt': u.created_at.isoformat()})
    if own:
        d.update({'mustChangePassword': u.must_change_password, 'admin': u.role == 'superadmin'})
    return d


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    currentPassword = serializers.CharField(max_length=128, trim_whitespace=False)
    newPassword = serializers.CharField(max_length=128, trim_whitespace=False)


class UserCreateSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120)
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=ROLES, required=False, default='staff')
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    title = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class UserUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120, required=False)
    role = serializers.ChoiceField(choices=ROLES, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    active = serializers.BooleanField(required=False)


class ResetPasswordSerializer(serializers.Serializer):
    newPassword = serializers.CharField(max_length=128, trim_whitespace=False)


class ProfileSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
