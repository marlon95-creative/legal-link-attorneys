import time

from django.conf import settings
from django.http import JsonResponse

from .auth import issue_token, set_cookie

SAFE = ('GET', 'HEAD', 'OPTIONS')


class CsrfHeaderMiddleware:
    """Cross-site requests cannot set custom headers without a CORS pre-flight, which our allow-list refuses.
    Every state-changing API call must therefore carry X-Requested-With: LLA-WEB."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/api/') and request.method not in SAFE and request.headers.get('X-Requested-With') != 'LLA-WEB':
            return JsonResponse({'status': 403, 'error': 'CSRF_HEADER_MISSING', 'message': 'Request rejected.'}, status=403)
        return self.get_response(request)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        r = self.get_response(request)
        r.headers.setdefault('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        r.headers.setdefault('X-Content-Type-Options', 'nosniff')
        r.headers.setdefault('Referrer-Policy', 'no-referrer')
        r.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()')
        r.headers.setdefault('Cross-Origin-Resource-Policy', 'same-site')
        r.headers['Cache-Control'] = 'no-store'
        r.headers['Pragma'] = 'no-cache'
        return r


class SessionRefreshMiddleware:
    """Sliding idle timeout: re-issue the cookie when the token is older than 5 minutes, never beyond the absolute limit."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        r = self.get_response(request)
        claims = getattr(request, '_lla_claims', None)
        user = getattr(request, 'user', None)
        if claims and user is not None and getattr(user, 'is_authenticated', False) and r.status_code < 400 and 'Set-Cookie' not in r.headers \
                and not r.cookies.get(settings.SESSION_COOKIE_NAME_LLA) and time.time() - claims['iat'] > 300 and time.time() < claims['oat']:
            token, exp, _ = issue_token(user, absolute_deadline=claims['oat'])
            set_cookie(r, token, exp)
        return r
