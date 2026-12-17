from django.http import FileResponse
from django.utils import timezone
from rest_framework.parsers import JSONParser, MultiPartParser
from django.core.files.base import ContentFile
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from common.errors import ApiError, fail
from common.notify import label, notify
from common.util import audit, clean, iso_date
from crm.models import Client
from matters.access import check_matter_id, scope_by_matter
from portal.settings_store import get_settings

from .files import file_path, remove_file, safe_filename, store_file, validate_upload
from .models import Document

DOC_FLOW = ['Draft', 'In Review', 'Approved', 'Signed', 'Filed']


def doc_json(d):
    return {'id': str(d.id), 'matterId': str(d.matter_id) if d.matter_id else '', 'clientId': str(d.client_id) if d.client_id else '', 'person': d.person,
            'generated': d.generated, 'template': d.template, 'createdBy': str(d.created_by_id) if d.created_by_id else None, 'folder': d.folder, 'name': d.name, 'category': d.category, 'status': d.status,
            'reviewer': str(d.reviewer_id) if d.reviewer_id else None, 'createdAt': iso_date(d.created_at), 'updatedAt': iso_date(d.updated_at),
            'versions': [{k: v for k, v in x.items() if k != 'stored'} for x in d.versions or []]}


def get_doc(user, pk):
    try:
        return scope_by_matter(Document.objects.all(), user).get(pk=pk)
    except Exception:
        raise ApiError('Not found.', 404, 'NOT_FOUND')


def new_version(d, f, user, cfg, note=''):
    name, ext = validate_upload(f, cfg)
    stored = store_file(f)
    d.versions = [*(d.versions or []), {'v': len(d.versions or []) + 1, 'filename': name, 'size': f.size, 'type': f.content_type or ext,
                                         'by': str(user.id), 'at': timezone.now().isoformat(), 'note': note, 'stored': stored}]
    return name


def _owner(request):
    """A document belongs to a case, to a client, or both. Returns (matter, client)."""
    p = request.data
    matter = check_matter_id(request.user, p.get('matterId'), required=False)
    client = matter.client if matter else None
    if not client and p.get('clientId'):
        try:
            client = Client.objects.filter(pk=p.get('clientId')).first()
        except Exception:
            client = None
        if not client:
            fail({'clientId': 'Choose a client.'})
    if not matter and not client:
        fail({'clientId': 'Choose the client or the case this document belongs to.'})
    return matter, client


def _where(matter, client):
    return label(matter) if matter else f'client {client.name}'


class DocumentViewSet(ViewSet):
    perms = {'list': 'docs.read', 'create': 'docs.upload', 'add_version': 'docs.upload', 'download': 'docs.read', 'advance': 'docs.upload',
             'destroy': 'docs.delete', 'generate': 'docs.generate', 'partial_update': 'docs.upload'}
    parser_classes = [JSONParser, MultiPartParser]

    def list(self, request):
        return Response([doc_json(d) for d in scope_by_matter(Document.objects.all(), request.user)])

    def create(self, request):
        matter, client = _owner(request)
        folder = clean(request.data.get('folder'), 80)
        if not folder:
            fail({'folder': 'Choose a folder.'})
        cfg = get_settings()
        f = request.FILES.get('file')
        d = Document(matter=matter, client=client, person=clean(request.data.get('person'), 120), folder=folder, category=folder, status='Draft',
                     versions=[], created_by=request.user)
        name = new_version(d, f, request.user, cfg)
        d.name = clean(request.data.get('name'), 200) or name.rsplit('.', 1)[0]
        d.save()
        audit(request, 'document.upload', 'document', d.id, f'{d.name} -> {folder} ({_where(matter, client)})')
        notify(f'{request.user.name} added the document "{d.name}" to {_where(matter, client)}.', matter, request.user)
        return Response(doc_json(d), status=201)

    def partial_update(self, request, pk=None):
        d = get_doc(request.user, pk)
        p = request.data if isinstance(request.data, dict) else {}
        if 'name' in p:
            d.name = clean(p['name'], 200) or d.name
        if 'folder' in p and clean(p['folder'], 80):
            d.folder = d.category = clean(p['folder'], 80)
        if 'person' in p:
            d.person = clean(p['person'], 120)
        d.save()
        audit(request, 'document.update', 'document', d.id, d.name)
        return Response(doc_json(d))

    def generate(self, request):
        """Create a document from a template, filled with what the system knows about the client, the case and the chosen person,
        and store it as an ordinary document so it can be found, reviewed, replaced and downloaded like any other."""
        from .generate import MIME, build_docx, make_context
        from .templates_lib import TEMPLATES
        p = request.data if isinstance(request.data, dict) else {}
        t = TEMPLATES.get(p.get('template'))
        if not t:
            fail({'template': 'Choose a document type.'})
        matter, client = _owner(request)
        contact = None
        if p.get('contactIndex') not in (None, ''):
            try:
                contact = (client.contacts or [])[int(p['contactIndex'])]
            except (ValueError, IndexError, TypeError):
                fail({'contactIndex': 'Choose a person from the list.'})
        if t['corporate'] and client.type != 'Corporate':
            fail({'template': f'"{t["title"]}" is only for corporate clients.'})
        raw = p.get('fields') if isinstance(p.get('fields'), dict) else {}
        fields, errs = {}, {}
        for f in t['fields']:
            val = clean(raw.get(f['name']), 4000) or f['default']
            if f['required'] and not val:
                errs['fields.' + f['name']] = f'{f["label"]} is required.'
            fields[f['name']] = val
        if errs:
            fail(errs)
        ctx = make_context(client, matter, contact, request.user, fields)
        data = build_docx(p['template'], ctx)
        if len(data) > get_settings()['maxFileMB'] * 1048576:
            raise ApiError('The generated document is too large.', 413, 'PAYLOAD_TOO_LARGE')
        who = f' - {contact["name"]}' if contact else ''
        base = clean(p.get('name'), 160) or f'{t["title"]} - {client.name}{who}'
        up = ContentFile(data, name=safe_filename(base) + '.docx')
        up.content_type = MIME
        d = Document(matter=matter, client=client, person=contact['name'] if contact else '', folder=t['folder'], category=t['folder'], status='Draft', versions=[],
                     generated=True, template=p['template'], created_by=request.user, name=base)
        stored = store_file(up)
        d.versions = [{'v': 1, 'filename': safe_filename(base) + '.docx', 'size': len(data), 'type': MIME, 'by': str(request.user.id),
                       'at': timezone.now().isoformat(), 'note': f'Generated from the "{t["title"]}" template', 'stored': stored}]
        d.save()
        audit(request, 'document.generate', 'document', d.id, f'{t["title"]} for {_where(matter, client)}')
        notify(f'{request.user.name} generated a {t["title"].lower()} for {_where(matter, client)}.', matter, request.user)
        return Response(doc_json(d), status=201)

    def add_version(self, request, pk=None):
        d = get_doc(request.user, pk)
        new_version(d, request.FILES.get('file'), request.user, get_settings())
        d.status = 'Draft'
        d.save()
        audit(request, 'document.version', 'document', d.id, f'{d.name}: version {len(d.versions)}')
        return Response(doc_json(d), status=201)

    def download(self, request, pk=None, v=None):
        d = get_doc(request.user, pk)
        try:
            ver = next(x for x in d.versions if str(x['v']) == str(v))
        except StopIteration:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        path = file_path(ver.get('stored'))
        if not path.exists():
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        audit(request, 'document.download', 'document', d.id, f'{d.name} v{ver["v"]}')
        resp = FileResponse(open(path, 'rb'), as_attachment=True, filename=safe_filename(ver['filename']), content_type='application/octet-stream')
        resp['X-Content-Type-Options'] = 'nosniff'
        resp['Cache-Control'] = 'no-store'
        return resp

    def advance(self, request, pk=None):
        """Every staff member can move a document along: Draft, In Review, Approved, Signed, Filed (or back)."""
        d = get_doc(request.user, pk)
        direction = request.data.get('direction') if isinstance(request.data, dict) else None
        if direction not in ('forward', 'back'):
            fail({'direction': 'Choose forward or back.'})
        i = DOC_FLOW.index(d.status) if d.status in DOC_FLOW else 0
        j = i + (1 if direction == 'forward' else -1)
        if j < 0 or j >= len(DOC_FLOW):
            raise ApiError('The document cannot move any further.', 409, 'CONFLICT')
        old, d.status, d.reviewer = d.status, DOC_FLOW[j], request.user
        d.save()
        audit(request, 'document.review', 'document', d.id, f'{d.name}: {old} -> {d.status}')
        return Response(doc_json(d))

    def destroy(self, request, pk=None):
        """Any staff member can remove a document they can reach. The stored files are deleted too, and the removal is audited."""
        d = get_doc(request.user, pk)
        for x in d.versions or []:
            remove_file(x.get('stored'))
        audit(request, 'document.delete', 'document', d.id, d.name)
        d.delete()
        return Response(status=204)


class TemplateListView(APIView):
    perms = {'get': 'docs.generate'}

    def get(self, request):
        from .templates_lib import catalogue
        return Response(catalogue())
