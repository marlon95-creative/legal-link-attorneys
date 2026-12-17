import re
import time

from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from accounts.models import User
from common.errors import ApiError, fail
from common.notify import notify
from common.util import EMAIL_RE, PHONE_RE, audit, clean, client_ip
from documents.files import file_path, remove_file, safe_filename, store_file

from .models import Lawyer

KINDS = ['Advocate', 'Lawyer', 'Associate', 'Notary']
PHOTO_TYPES = {'jpg': ('image/jpeg', [b'\xff\xd8\xff']), 'jpeg': ('image/jpeg', [b'\xff\xd8\xff']), 'png': ('image/png', [b'\x89PNG\r\n\x1a\n']), 'webp': ('image/webp', [b'RIFF'])}
MAX_PHOTO = 3 * 1048576


def _contact(l):
    """Direct contact shown to the public: the profile's own details, else those of the linked staff account."""
    if not l.show_contact:
        return {'email': '', 'phone': '', 'whatsapp': ''}
    u = l.user if l.user_id and l.user.is_active else None
    return {'email': l.email or (u.email if u else ''), 'phone': l.phone or (u.phone if u else ''), 'whatsapp': l.whatsapp}


def public_json(l):
    c = _contact(l)
    return {'id': str(l.id), 'name': l.full_name, 'kind': l.kind, 'position': l.position, 'rollNo': l.roll_no, 'qualifications': l.qualifications, 'bio': l.bio,
            'specialisations': l.specialisations or [], 'languages': l.languages or [], **c,
            'photo': f'/api/v1/public/lawyers/{l.id}/photo?v={int(l.updated_at.timestamp())}' if l.photo_stored else ''}


def admin_json(l):
    return {**public_json(l), 'email': l.email, 'phone': l.phone, 'whatsapp': l.whatsapp, 'showContact': l.show_contact, 'published': l.published,
            'sortOrder': l.sort_order, 'userId': str(l.user_id) if l.user_id else None, 'updatedAt': l.updated_at.isoformat(),
            'effective': _contact(l)}


class PublicReadThrottle(SimpleRateThrottle):
    scope = 'public_read'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': client_ip(request)}


class PublicLawyers(APIView):
    """The list the website shows. It is read on every page view (and refreshed in the open page), so a profile the Super Admin adds,
    edits, hides or deletes appears or disappears for visitors straight away."""
    authentication_classes = []
    public_actions = ('get',)
    throttle_classes = [PublicReadThrottle]

    def get(self, request):
        return Response([public_json(l) for l in Lawyer.objects.filter(published=True).select_related('user')])


class PublicLawyerPhoto(APIView):
    authentication_classes = []
    public_actions = ('get',)
    throttle_classes = [PublicReadThrottle]

    def get(self, request, pk):
        try:
            l = Lawyer.objects.get(pk=pk, published=True)
            path = file_path(l.photo_stored)
        except (Lawyer.DoesNotExist, ValidationError, ValueError, ApiError):
            raise Http404
        if not path.exists():
            raise Http404
        resp = FileResponse(open(path, 'rb'), content_type=l.photo_type or 'application/octet-stream')
        resp['Content-Disposition'] = 'inline; filename="profile"'
        resp['Cache-Control'] = 'public, max-age=60'
        resp['Cross-Origin-Resource-Policy'] = 'same-origin'
        return resp


def _list(v, limit, item):
    if isinstance(v, str):
        v = [x for x in re.split(r'[\n,;]+', v)]
    if not isinstance(v, list):
        return []
    return [clean(x, item) for x in v if clean(x, item)][:limit]


class LawyerViewSet(ViewSet):
    perms = {k: 'lawyers.manage' for k in ('list', 'create', 'partial_update', 'destroy', 'photo', 'delete_photo')}
    parser_classes = [JSONParser, MultiPartParser]

    @staticmethod
    def _get(pk):
        try:
            return Lawyer.objects.select_related('user').get(pk=pk)
        except (Lawyer.DoesNotExist, ValidationError, ValueError, TypeError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')

    def list(self, request):
        return Response([admin_json(l) for l in Lawyer.objects.select_related('user')])

    @staticmethod
    def _apply(l, p, creating):
        e = {}
        if creating or 'name' in p:
            name = clean(p.get('name'), 120)
            if len(name) < 2:
                e['name'] = 'Enter the full name.'
            l.full_name = name or l.full_name
        if 'kind' in p or creating:
            if (p.get('kind') or 'Advocate') not in KINDS:
                e['kind'] = 'Choose Advocate, Lawyer, Associate or Notary.'
            else:
                l.kind = p.get('kind') or 'Advocate'
        for key, attr, n in (('position', 'position', 120), ('rollNo', 'roll_no', 40), ('qualifications', 'qualifications', 2000), ('bio', 'bio', 4000)):
            if key in p:
                setattr(l, attr, clean(p[key], n))
        if 'specialisations' in p:
            l.specialisations = _list(p['specialisations'], 15, 80)
        if 'languages' in p:
            l.languages = _list(p['languages'], 10, 40)
        if 'email' in p:
            em = clean(p['email'], 254)
            if em and not EMAIL_RE.match(em):
                e['email'] = 'Enter a valid email address.'
            l.email = em
        for key, attr in (('phone', 'phone'), ('whatsapp', 'whatsapp')):
            if key in p:
                ph = clean(p[key], 30)
                if ph and not PHONE_RE.match(ph):
                    e[key] = 'Enter a valid phone number.'
                setattr(l, attr, ph)
        if 'showContact' in p:
            l.show_contact = p['showContact'] is True
        if 'published' in p:
            l.published = p['published'] is True
        if 'sortOrder' in p:
            try:
                l.sort_order = max(0, min(int(p['sortOrder']), 9999))
            except (ValueError, TypeError):
                e['sortOrder'] = 'Enter a number.'
        if 'userId' in p:
            if p['userId']:
                try:
                    u = User.objects.filter(pk=p['userId'], is_active=True).first()
                except (ValidationError, ValueError, TypeError):
                    u = None
                if not u:
                    e['userId'] = 'Choose an active staff account.'
                else:
                    l.user = u
            else:
                l.user = None
        if e:
            fail(e)

    def create(self, request):
        l = Lawyer()
        self._apply(l, request.data if isinstance(request.data, dict) else {}, True)
        l.save()
        audit(request, 'lawyer.create', 'lawyer', l.id, l.full_name)
        if l.published:
            notify(f'{l.full_name} was added to the lawyers shown on the website.', None, request.user)
        return Response(admin_json(l), status=201)

    def partial_update(self, request, pk=None):
        l = self._get(pk)
        self._apply(l, request.data if isinstance(request.data, dict) else {}, False)
        l.save()
        audit(request, 'lawyer.update', 'lawyer', l.id, l.full_name)
        return Response(admin_json(l))

    def destroy(self, request, pk=None):
        l = self._get(pk)
        remove_file(l.photo_stored)
        audit(request, 'lawyer.delete', 'lawyer', l.id, l.full_name)
        notify(f'{l.full_name} was removed from the lawyers shown on the website.', None, request.user)
        l.delete()
        return Response(status=204)

    def photo(self, request, pk=None):
        l = self._get(pk)
        f = request.FILES.get('photo')
        if f is None:
            fail({'photo': 'Choose a photo.'})
        name = safe_filename(f.name)
        ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
        if ext not in PHOTO_TYPES:
            raise ApiError('Photos must be JPG, PNG or WebP.', 415, 'UNSUPPORTED_MEDIA_TYPE')
        if f.size > MAX_PHOTO:
            raise ApiError('The photo must be 3 MB or smaller.', 413, 'PAYLOAD_TOO_LARGE')
        head = f.read(16)
        f.seek(0)
        mime, sigs = PHOTO_TYPES[ext]
        if not any(head.startswith(s) for s in sigs) or (ext == 'webp' and head[8:12] != b'WEBP'):
            raise ApiError('The file content does not match a photo.', 415, 'UNSUPPORTED_MEDIA_TYPE')
        old = l.photo_stored
        l.photo_stored, l.photo_type = store_file(f), mime
        l.save()
        remove_file(old)
        audit(request, 'lawyer.photo', 'lawyer', l.id, l.full_name)
        return Response(admin_json(l))

    def delete_photo(self, request, pk=None):
        l = self._get(pk)
        remove_file(l.photo_stored)
        l.photo_stored = l.photo_type = ''
        l.save()
        audit(request, 'lawyer.photo_delete', 'lawyer', l.id, l.full_name)
        return Response(admin_json(l))
