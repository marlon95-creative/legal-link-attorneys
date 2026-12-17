"""One error shape for the whole API: {status, error, message, fields?}. Never leaks internals."""
import logging

from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response

log = logging.getLogger('lla.api')


class ApiError(Exception):
    def __init__(self, message, status=400, code='BAD_REQUEST', fields=None):
        super().__init__(message)
        self.message, self.status, self.code, self.fields = message, status, code, fields


def fail(fields, message='Please correct the highlighted fields.'):
    """Raise a 422 with per-field messages."""
    raise ApiError(message, 422, 'VALIDATION_FAILED', {k: v for k, v in fields.items() if v})


def body(status, code, message, fields=None):
    b = {'status': status, 'error': code, 'message': message}
    if fields:
        b['fields'] = fields
    return Response(b, status=status)


def _first(v):
    while isinstance(v, (list, tuple, dict)) and v:
        v = next(iter(v.values())) if isinstance(v, dict) else v[0]
    return str(v)


def _flatten(detail):
    """DRF error detail -> {field: first message}. Nested errors (list items) collapse onto the parent field."""
    if isinstance(detail, dict):
        return {('form' if k == 'non_field_errors' else str(k)): _first(v) for k, v in detail.items()}
    return {'form': _first(detail)}


def exception_handler(exc, context):
    if isinstance(exc, ApiError):
        return body(exc.status, exc.code, exc.message, exc.fields)
    if isinstance(exc, exceptions.ValidationError):
        return body(422, 'VALIDATION_FAILED', 'Please correct the highlighted fields.', _flatten(exc.detail))
    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        return body(401, 'UNAUTHENTICATED', 'Please sign in.')
    if isinstance(exc, exceptions.PermissionDenied):
        return body(403, 'FORBIDDEN', 'You do not have permission to do this.')
    if isinstance(exc, (Http404, exceptions.NotFound)):
        return body(404, 'NOT_FOUND', 'Not found.')
    if isinstance(exc, exceptions.Throttled):
        r = body(429, 'RATE_LIMITED', 'Too many requests. Please try again later.')
        if exc.wait:
            r['Retry-After'] = str(int(exc.wait))
        return r
    if isinstance(exc, exceptions.UnsupportedMediaType):
        return body(415, 'UNSUPPORTED_MEDIA_TYPE', 'Unsupported content type.')
    if isinstance(exc, exceptions.MethodNotAllowed):
        return body(405, 'METHOD_NOT_ALLOWED', 'Method not allowed.')
    if isinstance(exc, exceptions.ParseError):
        return body(400, 'BAD_REQUEST', 'The request body could not be read.')
    if isinstance(exc, exceptions.APIException):
        return body(getattr(exc, 'status_code', 400), 'BAD_REQUEST', 'The request could not be processed.')
    log.exception('Unhandled error', exc_info=exc)
    return body(500, 'SERVER_ERROR', 'Something went wrong. Please try again.')
