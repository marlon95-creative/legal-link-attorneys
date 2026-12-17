import logging
import threading

from django.conf import settings
from django.core.mail import EmailMessage

from .util import clean, one_line

log = logging.getLogger('lla.mail')


def _send(msg):
    try:
        msg.send(fail_silently=False)
    except Exception:  # a mail problem must never lose the enquiry, which is already stored
        log.exception('Could not send service request e-mail')


def send_service_request(lead):
    """E-mail the firm's professional address. Input is single-lined for headers; the body is plain text."""
    body = '\n'.join([
        f'New service request {lead.ref} ({lead.kind}) from the website', '',
        f'Name: {one_line(lead.name)}', f'Email: {one_line(lead.email)}', f'Phone: {one_line(lead.phone) or "-"}',
        f'Practice area: {one_line(lead.service)}', f'Preferred lawyer: {one_line(lead.lawyer)}',
        f'Preferred date/time: {one_line((lead.pref_date + " " + lead.pref_time).strip()) or "-"}', '',
        'Message:', clean(lead.description, 4000), '', '-- Sent automatically by the Legal Link Attorneys website.'])
    msg = EmailMessage(subject=f'[Website] {lead.ref}: {one_line(lead.service, 80)} ({one_line(lead.name, 60)})', body=body,
                       from_email=settings.DEFAULT_FROM_EMAIL, to=[settings.FIRM_EMAIL], reply_to=[one_line(lead.email)])
    if settings.TESTING:
        _send(msg)
    else:
        threading.Thread(target=_send, args=(msg,), daemon=True).start()
