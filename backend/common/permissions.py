"""Permission helpers and the default-deny DRF permission class."""
from rest_framework.permissions import BasePermission

from .errors import ApiError
from .roles import ADMIN_ONLY, ALL_PERMS, MATRIX, ROLES  # noqa: F401  (re-exported)


def perms_of(user):
    if user.role == 'superadmin':
        return list(ALL_PERMS)
    return sorted(MATRIX.get(user.role, set()))


def has_perm(user, perm):
    if not user or not getattr(user, 'is_active', False):
        return False
    return user.role == 'superadmin' or perm in MATRIX.get(user.role, set())


def require(user, perm):
    if not has_perm(user, perm):
        raise ApiError('You do not have permission to do this.', 403, 'FORBIDDEN')


class ActionPermission(BasePermission):
    """Default deny. A view must declare `perms = {action_or_method: permission | None}`.
    `None` means any signed-in staff member. Views listing `public_actions` skip authentication."""

    def has_permission(self, request, view):
        action = getattr(view, 'action', None) or request.method.lower()
        if action in getattr(view, 'public_actions', ()):
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False  # becomes 401 through CookieJWTAuthentication.authenticate_header
        if user.must_change_password and action not in getattr(view, 'allow_pending_password', ()):
            raise ApiError('You must set a new password before continuing.', 403, 'PASSWORD_CHANGE_REQUIRED')
        perms = getattr(view, 'perms', {})
        if action not in perms:
            return False
        need = perms[action]
        if need is None:
            return True
        return any(has_perm(user, n) for n in need) if isinstance(need, (tuple, list)) else has_perm(user, need)
