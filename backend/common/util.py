import re
from datetime import date

from django.conf import settings
from django.db import transaction

EMAIL_RE = re.compile(r'^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$')
PHONE_RE = re.compile(r'^[+()\d\s-]{7,20}$')
CTRL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def clean(v, limit=2000):
    """Trim, strip control characters, cap length. Used for every free-text field."""
    if v is None:
        return ''
    return CTRL_RE.sub('', str(v)).strip()[:limit]


def one_line(v, limit=200):
    """For anything that ends up in an e-mail header: no line breaks at all."""
    return re.sub(r'[\r\n\t]+', ' ', clean(v, limit))


def client_ip(request):
    if settings.TRUST_PROXY_IP:
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if xff:
            return xff.split(',')[0].strip()[:45]
    return (request.META.get('REMOTE_ADDR') or '')[:45]


def iso_date(d):
    return d.isoformat() if d else ''


def next_seq(name):
    """Atomic gap-free counters (matter, invoice, receipt, quote, enquiry)."""
    from portal.models import Counter
    with transaction.atomic():
        c, _ = Counter.objects.select_for_update().get_or_create(name=name, defaults={'value': 0})
        c.value += 1
        c.save(update_fields=['value'])
        return c.value


def year():
    return date.today().year


def audit(request, action, entity, entity_id, detail=''):
    from portal.models import AuditLog
    u = getattr(request, 'user', None)
    authed = u is not None and getattr(u, 'is_authenticated', False)
    AuditLog.objects.create(
        user=u if authed else None, user_name=u.name if authed else 'Public visitor',
        action=action[:60], entity=entity[:40], entity_id=str(entity_id)[:80], detail=clean(detail, 500),
        ip=client_ip(request) or None)
