import hashlib
import time

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from common.auth import clear_cookie, issue_token, set_cookie
from common.errors import ApiError, fail
from common.permissions import ROLES
from common.util import PHONE_RE, audit, clean, client_ip

from .models import User
from .password_policy import check_password
from .serializers import (ChangePasswordSerializer, LoginSerializer, ProfileSerializer, ResetPasswordSerializer, UserCreateSerializer,
                          UserUpdateSerializer, user_json)

MAX_FAILS, LOCK_SECONDS = 5, 900
_dummy = {}


def _fail_key(email):
    return 'login-fail:' + hashlib.sha256(email.strip().lower().encode()).hexdigest()


def _burn_hash_time(password):
    """Unknown e-mail: still pay for one hash so timing does not reveal which addresses exist."""
    if 'u' not in _dummy:
        u = User(email='x@example.invalid')
        u.set_password('not-a-real-password')
        _dummy['u'] = u
    _dummy['u'].check_password(password)


IP_FAIL_LIMIT, IP_FAIL_WINDOW = 40, 300


def _ip_key(request):
    return 'login-ip:' + client_ip(request)


class LoginView(APIView):
    authentication_classes = []
    public_actions = ('post',)

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email, password = s.validated_data['email'].strip().lower(), s.validated_data['password']
        key = _fail_key(email)
        # Only FAILED attempts count against an address, so a whole office signing in together is never throttled,
        # while a single address guessing passwords is stopped quickly. Each account also locks on its own below.
        if (cache.get(_ip_key(request)) or 0) >= IP_FAIL_LIMIT:
            raise ApiError('Too many failed attempts from this network. Try again in a few minutes.', 429, 'RATE_LIMITED')
        if (cache.get(key) or 0) >= MAX_FAILS:
            raise ApiError('Too many failed attempts. Try again in 15 minutes.', 423, 'ACCOUNT_LOCKED')
        user = User.objects.filter(email=email).first()
        ok = False
        if user is not None and user.is_active:
            ok = user.check_password(password)
        else:
            _burn_hash_time(password)
        if not ok:
            for k, ttl in ((key, LOCK_SECONDS), (_ip_key(request), IP_FAIL_WINDOW)):
                try:
                    cache.incr(k)
                except ValueError:
                    cache.set(k, 1, ttl)
            audit(request, 'auth.login_failed', 'user', user.id if user else '-', 'Failed sign-in attempt')
            raise ApiError('Invalid email or password.', 401, 'BAD_CREDENTIALS')
        cache.delete(key)
        user.last_login_at = timezone.now()
        user.save(update_fields=['last_login_at'])
        request.user = user
        audit(request, 'auth.login', 'user', user.id, 'Signed in')
        token, exp, _ = issue_token(user)
        resp = Response({'user': user_json(user, own=True)})
        set_cookie(resp, token, exp)
        return resp


class LogoutView(APIView):
    authentication_classes = []
    public_actions = ('post',)

    def post(self, request):
        resp = Response(status=status.HTTP_204_NO_CONTENT)
        clear_cookie(resp)
        return resp


class MeView(APIView):
    perms = {'get': None}
    allow_pending_password = ('get',)

    def get(self, request):
        return Response({'user': user_json(request.user, own=True)})


class SessionView(APIView):
    """Public probe used when the website loads: always 200, `user` is null when nobody is signed in.
    Unlike /auth/me this never answers 401, so visitors who are not staff see no failed request in their browser."""
    authentication_classes = []
    public_actions = ('get',)

    def get(self, request):
        from common.auth import CookieJWTAuthentication
        try:
            found = CookieJWTAuthentication().authenticate(request)
        except Exception:
            found = None
        if not found:
            resp = Response({'user': None})
            if request.COOKIES.get(settings.SESSION_COOKIE_NAME_LLA):
                clear_cookie(resp)
            return resp
        return Response({'user': user_json(found[0], own=True)})


class ChangePasswordView(APIView):
    perms = {'post': None}
    allow_pending_password = ('post',)

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        u = request.user
        if not u.check_password(s.validated_data['currentPassword']):
            fail({'currentPassword': 'Current password is not correct.'})
        new = s.validated_data['newPassword']
        if new == s.validated_data['currentPassword']:
            fail({'newPassword': 'Choose a password different from the current one.'})
        check_password(new, u.email, 'newPassword')
        u.set_password(new)
        u.must_change_password = False
        u.token_version += 1
        u.save(update_fields=['password', 'must_change_password', 'token_version'])
        audit(request, 'auth.password_change', 'user', u.id, 'Own password changed')
        resp = Response(status=status.HTTP_204_NO_CONTENT)
        token, exp, _ = issue_token(u)
        set_cookie(resp, token, exp)
        return resp


class ProfileView(APIView):
    """Any staff member customises their own job title and phone. A title is only a label: it changes no access."""
    perms = {'patch': 'profile.edit'}

    def patch(self, request):
        s = ProfileSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d, u = s.validated_data, request.user
        if 'title' in d:
            u.title = clean(d['title'], 120)
        if 'phone' in d:
            phone = clean(d['phone'], 30)
            if phone and not PHONE_RE.match(phone):
                fail({'phone': 'Enter a valid phone number.'})
            u.phone = phone
        u.save(update_fields=['title', 'phone'])
        audit(request, 'user.profile', 'user', u.id, 'Own title or phone updated')
        return Response({'user': user_json(u, own=True)})


class UserViewSet(ViewSet):
    perms = {'list': 'team.read', 'create': 'team.manage', 'partial_update': 'team.manage', 'reset_password': 'team.manage', 'destroy': 'team.manage'}

    def list(self, request):
        qs = User.objects.all() if request.user.role == 'superadmin' else User.objects.filter(is_active=True)
        return Response([user_json(u, request.user) for u in qs])

    def create(self, request):
        s = UserCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        email = d['email'].strip().lower()
        if User.objects.filter(email=email).exists():
            fail({'email': 'An account with this email already exists.'})
        check_password(d['password'], email)
        u = User.objects.create_user(email=email, name=clean(d['name'], 120), role=d.get('role', 'staff'), password=d['password'],
                                     phone=clean(d.get('phone'), 30), title=clean(d.get('title'), 120), must_change_password=True)
        audit(request, 'user.create', 'user', u.id, f'{u.name} ({u.role})')
        return Response(user_json(u, request.user), status=201)

    def partial_update(self, request, pk=None):
        u = self._get(pk)
        s = UserUpdateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        demoting = ('role' in d and d['role'] != 'superadmin' and u.role == 'superadmin')
        deactivating = ('active' in d and d['active'] is False and u.is_active)
        if (demoting or deactivating):
            if u.pk == request.user.pk:
                raise ApiError('You cannot demote or deactivate your own account.', 409, 'CONFLICT')
            if u.role == 'superadmin' and User.objects.filter(role='superadmin', is_active=True).exclude(pk=u.pk).count() == 0:
                raise ApiError('There must always be one active Super Admin.', 409, 'CONFLICT')
        changes = []
        if 'name' in d:
            u.name = clean(d['name'], 120)
        if 'role' in d and d['role'] != u.role:
            changes.append(f'role {u.role} -> {d["role"]}')
            u.role = d['role']
        if 'phone' in d:
            u.phone = clean(d['phone'], 30)
        if 'title' in d:
            u.title = clean(d['title'], 120)
        if 'active' in d and d['active'] != u.is_active:
            changes.append('activated' if d['active'] else 'deactivated')
            u.is_active = d['active']
            if not d['active']:
                u.token_version += 1
        u.save()
        audit(request, 'user.update', 'user', u.id, f'{u.name}: ' + ('; '.join(changes) or 'details updated'))
        return Response(user_json(u, request.user))

    def reset_password(self, request, pk=None):
        u = self._get(pk)
        s = ResetPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        check_password(s.validated_data['newPassword'], u.email, 'newPassword')
        u.set_password(s.validated_data['newPassword'])
        u.must_change_password = True
        u.token_version += 1
        u.save(update_fields=['password', 'must_change_password', 'token_version'])
        cache.delete(_fail_key(u.email))
        audit(request, 'user.password_reset', 'user', u.id, f'Password reset for {u.name}')
        return Response(status=204)

    def destroy(self, request, pk=None):
        """Permanently remove a staff account. Their past work stays; it is shown as written by a former staff member.
        Deactivating (PATCH active=false) is the reversible alternative."""
        u = self._get(pk)
        if u.pk == request.user.pk:
            raise ApiError('You cannot delete your own account.', 409, 'CONFLICT')
        if u.role == 'superadmin' and User.objects.filter(role='superadmin', is_active=True).exclude(pk=u.pk).count() == 0:
            raise ApiError('There must always be one active Super Admin.', 409, 'CONFLICT')
        label = f'{u.name} <{u.email}>'
        cache.delete(_fail_key(u.email))
        u.delete()
        audit(request, 'user.delete', 'user', pk, label)
        return Response(status=204)

    @staticmethod
    def _get(pk):
        try:
            return User.objects.get(pk=pk)
        except (ObjectDoesNotExist, ValidationError, ValueError, TypeError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
