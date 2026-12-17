"""JWT in an HttpOnly cookie. The token is never exposed to JavaScript or returned in a body."""
import time

import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


def issue_token(user, absolute_deadline=None):
    now = int(time.time())
    oat = absolute_deadline or now + settings.JWT_ABSOLUTE_HOURS * 3600
    exp = min(now + settings.JWT_IDLE_MINUTES * 60, oat)
    return jwt.encode({'sub': str(user.pk), 'tv': user.token_version, 'iat': now, 'exp': exp, 'oat': oat}, settings.JWT_SECRET, algorithm='HS256'), exp, oat


def set_cookie(response, token, exp):
    response.set_cookie(settings.SESSION_COOKIE_NAME_LLA, token, max_age=max(1, exp - int(time.time())), httponly=True,
                        secure=settings.COOKIE_SECURE, samesite='Strict', path='/api/')


def clear_cookie(response):
    response.delete_cookie(settings.SESSION_COOKIE_NAME_LLA, path='/api/', samesite='Strict')


class CookieJWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        token = request.COOKIES.get(settings.SESSION_COOKIE_NAME_LLA)
        if not token:
            return None
        try:
            claims = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'], options={'require': ['exp', 'sub', 'tv', 'oat']})
        except jwt.PyJWTError:
            raise AuthenticationFailed('Invalid session.')
        from accounts.models import User
        try:
            user = User.objects.get(pk=claims['sub'], is_active=True)
        except (User.DoesNotExist, ValueError, Exception):
            raise AuthenticationFailed('Invalid session.')
        if user.token_version != claims['tv']:
            raise AuthenticationFailed('Session ended.')
        request._request._lla_claims = claims
        return user, claims

    def authenticate_header(self, request):
        return 'Cookie realm="lla"'
