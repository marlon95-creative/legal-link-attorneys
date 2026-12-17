"""System notices: short, privacy-safe lines written to the shared firm feed so nobody misses what is happening.
They carry the matter reference and title (which every staff member can already see in the case tracker) but never
client messages, enquiry text, fees, or document contents."""
import logging

log = logging.getLogger('lla.notify')


def notify(text, matter=None, actor=None):
    from django.db import transaction
    from work.models import Notice
    try:
      with transaction.atomic():
        Notice.objects.create(kind='system', author=None, author_name=(actor.name if actor is not None and getattr(actor, 'is_authenticated', False) else ''),
                              matter=matter, body=str(text)[:500], read_by=[str(actor.id)] if actor is not None and getattr(actor, 'is_authenticated', False) else [])
    except Exception:  # a feed problem must never undo the real work
        log.exception('Could not write notice')


def label(m):
    return f'{m.ref or "pending case"} ({m.title})'
