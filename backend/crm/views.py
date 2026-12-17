import re
from datetime import date

from django.core.exceptions import ObjectDoesNotExist, ValidationError

from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from common.errors import ApiError, fail
from common.mail import send_service_request
from common.notify import notify
from common.util import EMAIL_RE, PHONE_RE, audit, clean, client_ip, iso_date, next_seq

from .conflicts import run_conflict_check
from .models import Client, Lead

LEAD_STAGES = ['Enquiry', 'Conflict Check', 'Qualification', 'Consultation', 'Proposal', 'Engagement', 'Matter Creation']
SOURCES = ['Website', 'Referral', 'Walk-in', 'Phone', 'WhatsApp', 'Email', 'Other']


def client_json(c):
    return {'id': str(c.id), 'type': c.type, 'name': c.name, 'phone': c.phone, 'email': c.email, 'address': c.address, 'source': c.source,
            'notes': c.notes, 'idDetails': c.id_details, 'regNo': c.reg_no, 'tin': c.tin, 'contacts': c.contacts or [], 'createdAt': iso_date(c.created_at)}


def lead_json(l, viewer=None):
    """Unassigned enquiries show staff only the ref, type, practice area and date: the sender's name, contact details and message stay
    private until a staff member takes the enquiry (or the Super Admin assigns it)."""
    if viewer is not None and viewer.role != 'superadmin' and l.assigned_to_id != viewer.id:
        return {'id': str(l.id), 'ref': l.ref, 'name': '', 'email': '', 'phone': '', 'service': l.service, 'lawyer': '', 'prefDate': '', 'prefTime': '',
                'description': '', 'stage': l.stage, 'source': '', 'kind': l.kind, 'matterId': None, 'createdAt': l.created_at.isoformat(),
                'assignedTo': str(l.assigned_to_id) if l.assigned_to_id else None, 'restricted': True}
    return {'id': str(l.id), 'ref': l.ref, 'name': l.name, 'email': l.email, 'phone': l.phone, 'service': l.service, 'lawyer': l.lawyer,
            'prefDate': l.pref_date, 'prefTime': l.pref_time, 'description': l.description, 'stage': l.stage, 'source': l.source,
            'kind': l.kind, 'matterId': str(l.matter_id) if l.matter_id else None, 'createdAt': l.created_at.isoformat(),
            'assignedTo': str(l.assigned_to_id) if l.assigned_to_id else None, 'restricted': False}


class ClientSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=['Individual', 'Corporate'])
    name = serializers.CharField(max_length=200)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    email = serializers.CharField(max_length=254, required=False, allow_blank=True, default='')
    address = serializers.CharField(max_length=300, required=False, allow_blank=True, default='')
    source = serializers.CharField(max_length=40, required=False, allow_blank=True, default='Other')
    notes = serializers.CharField(max_length=4000, required=False, allow_blank=True, default='')
    idDetails = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')
    regNo = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    tin = serializers.CharField(max_length=40, required=False, allow_blank=True, default='')


def validate_client(d, partial=False):
    e = {}
    if not clean(d.get('name')):
        e['name'] = 'Enter the client name.'
    if d.get('email') and not EMAIL_RE.match(d['email']):
        e['email'] = 'Enter a valid email address.'
    if not partial and not clean(d.get('phone')):
        e['phone'] = 'Enter a phone number.'
    if d.get('phone') and not PHONE_RE.match(d['phone']):
        e['phone'] = 'Enter a valid phone number.'
    if d.get('type') == 'Corporate' and not clean(d.get('regNo')):
        e['regNo'] = 'Enter the company registration number.'
    if e:
        fail(e)


class ClientViewSet(ViewSet):
    perms = {'list': 'clients.read', 'retrieve': 'clients.read', 'create': 'clients.write', 'partial_update': 'clients.write', 'add_contact': 'clients.write',
             'edit_contact': 'clients.write', 'delete_contact': 'clients.write', 'destroy': 'delete.any'}

    @staticmethod
    def _get(pk):
        try:
            return Client.objects.get(pk=pk)
        except (ObjectDoesNotExist, ValidationError, ValueError, TypeError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')

    def list(self, request):
        return Response([client_json(c) for c in Client.objects.all()])

    def retrieve(self, request, pk=None):
        return Response(client_json(self._get(pk)))

    def create(self, request):
        s = ClientSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        validate_client(d)
        c = Client.objects.create(type=d['type'], name=clean(d['name'], 200), phone=clean(d['phone'], 30), email=clean(d['email'], 254),
                                  address=clean(d['address'], 300), source=clean(d['source'], 40) or 'Other', notes=clean(d['notes'], 4000),
                                  id_details=clean(d['idDetails'], 200), reg_no=clean(d['regNo'], 80), tin=clean(d['tin'], 40), contacts=[])
        audit(request, 'client.create', 'client', c.id, c.name)
        return Response(client_json(c), status=201)

    def partial_update(self, request, pk=None):
        c = self._get(pk)
        s = ClientSerializer(data={**client_json(c), **request.data}, partial=False)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        validate_client(d)
        c.type, c.name, c.phone, c.email = d['type'], clean(d['name'], 200), clean(d['phone'], 30), clean(d['email'], 254)
        c.address, c.source, c.notes = clean(d['address'], 300), clean(d['source'], 40) or 'Other', clean(d['notes'], 4000)
        c.id_details, c.reg_no, c.tin = clean(d['idDetails'], 200), clean(d['regNo'], 80), clean(d['tin'], 40)
        c.save()
        audit(request, 'client.update', 'client', c.id, c.name)
        return Response(client_json(c))

    @staticmethod
    def _contact(p, e):
        name, role = clean(p.get('name'), 120), clean(p.get('role'), 80)
        email, phone = clean(p.get('email'), 254), clean(p.get('phone'), 30)
        if len(name) < 2:
            e['name'] = 'Enter the contact name.'
        if email and not EMAIL_RE.match(email):
            e['email'] = 'Enter a valid email address.'
        if phone and not PHONE_RE.match(phone):
            e['phone'] = 'Enter a valid phone number.'
        return {'name': name, 'role': role or 'Contact', 'email': email, 'phone': phone, 'idNo': clean(p.get('idNo'), 60)}

    def add_contact(self, request, pk=None):
        """People the firm knows through a corporate client: directors, shareholders, company secretary, authorised signatories."""
        c = self._get(pk)
        e = {}
        item = self._contact(request.data, e)
        if e:
            fail(e)
        c.contacts = [*(c.contacts or []), item][:100]
        c.save(update_fields=['contacts'])
        audit(request, 'client.contact', 'client', c.id, f'Contact added: {item["name"]}')
        return Response(client_json(c), status=201)

    def edit_contact(self, request, pk=None, index=None):
        c = self._get(pk)
        if not str(index).isdigit() or int(index) >= len(c.contacts or []):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        e = {}
        item = self._contact({**c.contacts[int(index)], **(request.data if isinstance(request.data, dict) else {})}, e)
        if e:
            fail(e)
        contacts = list(c.contacts)
        contacts[int(index)] = item
        c.contacts = contacts
        c.save(update_fields=['contacts'])
        audit(request, 'client.contact', 'client', c.id, f'Contact updated: {item["name"]}')
        return Response(client_json(c))

    def delete_contact(self, request, pk=None, index=None):
        c = self._get(pk)
        if not str(index).isdigit() or int(index) >= len(c.contacts or []):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        contacts = list(c.contacts)
        gone = contacts.pop(int(index))
        c.contacts = contacts
        c.save(update_fields=['contacts'])
        audit(request, 'client.contact_delete', 'client', c.id, f'Contact removed: {gone.get("name")}')
        return Response(client_json(c))

    @transaction.atomic
    def destroy(self, request, pk=None):
        """Super Admin only. A client with cases or invoices is only deleted with ?cascade=1, which removes all of them too."""
        from billing.models import Invoice, Payment, Quote
        from matters.models import Matter
        from matters.services import purge_matter
        c = self._get(pk)
        matters, invoices, quotes = list(Matter.objects.filter(client=c)), Invoice.objects.filter(client=c), Quote.objects.filter(client=c)
        if (matters or invoices.exists() or quotes.exists()) and request.query_params.get('cascade') != '1':
            raise ApiError(f'This client has {len(matters)} case(s), {invoices.count()} invoice(s) and {quotes.count()} quote(s). Deleting the client deletes all of them.',
                           409, 'HAS_DEPENDENTS')
        Payment.objects.filter(client=c).delete()
        invoices.delete()
        quotes.delete()
        for m in matters:
            purge_matter(m)
        name = c.name
        c.delete()
        audit(request, 'client.delete', 'client', pk, name)
        return Response(status=204)


class LeadViewSet(ViewSet):
    perms = {'list': 'leads.read', 'partial_update': 'leads.write', 'claim': 'leads.write', 'destroy': 'delete.any'}

    @staticmethod
    def _get(pk):
        try:
            return Lead.objects.get(pk=pk)
        except (ObjectDoesNotExist, ValidationError, ValueError, TypeError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')

    def list(self, request):
        return Response([lead_json(l, request.user) for l in Lead.objects.all()])

    def partial_update(self, request, pk=None):
        from accounts.models import User
        l = self._get(pk)
        u, p = request.user, request.data if isinstance(request.data, dict) else {}
        if u.role != 'superadmin' and l.assigned_to_id != u.id:
            raise ApiError('This enquiry belongs to another staff member.', 403, 'FORBIDDEN')
        if 'assignedTo' in p:
            if u.role != 'superadmin':
                raise ApiError('Only the Super Admin can assign enquiries.', 403, 'FORBIDDEN')
            target = None
            if p['assignedTo']:
                try:
                    target = User.objects.filter(pk=p['assignedTo'], is_active=True).first()
                except (ValidationError, ValueError, TypeError):
                    target = None
                if not target:
                    fail({'assignedTo': 'Choose an active staff member.'})
            l.assigned_to = target
            l.save(update_fields=['assigned_to'])
            audit(request, 'lead.assign', 'lead', l.id, f'{l.ref} -> {target.name if target else "unassigned"}')
            notify(f'Service request {l.ref} {"was assigned to " + target.name if target else "was returned to the unassigned list"}.', None, u)
        if 'stage' in p:
            stage = p.get('stage')
            if stage not in LEAD_STAGES or stage == 'Matter Creation':
                fail({'stage': 'Choose a valid stage.'})
            if l.stage == 'Matter Creation':
                raise ApiError('This enquiry already became a matter.', 409, 'CONFLICT')
            l.stage = stage
            l.save(update_fields=['stage'])
            audit(request, 'lead.stage', 'lead', l.id, f'{l.ref} -> {stage}')
        return Response(lead_json(l, u))

    @transaction.atomic
    def claim(self, request, pk=None):
        """A staff member takes an unassigned enquiry. Only then can they read it."""
        from django.db.models import F  # noqa: F401
        try:
            l = Lead.objects.select_for_update().get(pk=pk)
        except (ObjectDoesNotExist, ValidationError, ValueError, TypeError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        if l.assigned_to_id and l.assigned_to_id != request.user.id:
            raise ApiError('Another staff member already took this enquiry.', 409, 'CONFLICT')
        l.assigned_to = request.user
        l.save(update_fields=['assigned_to'])
        audit(request, 'lead.claim', 'lead', l.id, f'{l.ref} taken by {request.user.name}')
        notify(f'Service request {l.ref} was taken by {request.user.name}.', None, request.user)
        return Response(lead_json(l, request.user))

    def destroy(self, request, pk=None):
        l = self._get(pk)
        audit(request, 'lead.delete', 'lead', l.id, l.ref)
        l.delete()
        return Response(status=204)


class ConflictCheckView(APIView):
    perms = {'post': 'matters.read'}

    def post(self, request):
        names = request.data.get('names') or []
        if not isinstance(names, list) or len(names) > 30:
            fail({'names': 'Provide up to 30 names.'})
        return Response({'hits': run_conflict_check([clean(n, 200) for n in names if isinstance(n, str)], request.data.get('clientId'))})


# ---------- Public service request (the only public write endpoint) ----------
class ServiceRequestThrottle(SimpleRateThrottle):
    scope = 'service_request'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': client_ip(request)}


class ServiceRequestView(APIView):
    authentication_classes = []
    public_actions = ('post',)
    throttle_classes = [ServiceRequestThrottle]

    def post(self, request):
        p = request.data if isinstance(request.data, dict) else {}
        kind = p.get('kind')
        if kind not in ('Consultation', 'Contact'):
            fail({'kind': 'Choose a request type.'})
        if clean(p.get('website')):  # honeypot field: real people leave it empty
            return Response({'reference': 'ENQ-0000'}, status=201)
        name, email, phone, desc = clean(p.get('name'), 200), clean(p.get('email'), 254), clean(p.get('phone'), 30), clean(p.get('description'), 4000)
        service, lawyer = clean(p.get('service'), 120), clean(p.get('lawyer'), 120)
        pref_date, pref_time = clean(p.get('prefDate'), 10), clean(p.get('prefTime'), 5)
        e = {}
        if len(name) < 2:
            e['name'] = 'Enter your full name.'
        if not EMAIL_RE.match(email):
            e['email'] = 'Enter a valid email address.'
        if phone and not PHONE_RE.match(phone):
            e['phone'] = 'Enter a valid phone number.'
        if pref_date:
            if not re.match(r'^\d{4}-\d{2}-\d{2}$', pref_date):
                e['prefDate'] = 'Choose a valid date.'
            elif pref_date < date.today().isoformat():
                e['prefDate'] = 'Choose a date from today onwards.'
        if pref_time and not re.match(r'^\d{2}:\d{2}$', pref_time):
            e['prefTime'] = 'Choose a valid time.'
        if kind == 'Consultation':
            if not service:
                e['service'] = 'Choose a practice area.'
            if not phone:
                e['phone'] = 'Enter a phone number so we can confirm the time.'
        if len(desc) < 10:
            e['description'] = 'Describe your enquiry in at least a sentence.'
        if e:
            fail(e)
        from directory.models import Lawyer
        owner = None
        if lawyer and lawyer.lower() != 'no preference':
            prof = Lawyer.objects.filter(full_name__iexact=lawyer, published=True, user__is_active=True).select_related('user').first()
            owner = prof.user if prof else None
        lead = Lead.objects.create(assigned_to=owner, ref=f'ENQ-{next_seq("enquiry"):04d}', name=name, email=email, phone=phone, service=service or 'General enquiry',
                                   lawyer=lawyer or 'No preference', pref_date=pref_date, pref_time=pref_time, description=desc,
                                   stage='Enquiry', source='Website', kind=kind)
        audit(request, 'lead.create', 'lead', lead.id, f'{lead.ref} ({kind}) from website')
        notify(f'New {"consultation request" if kind == "Consultation" else "enquiry"} {lead.ref} ({lead.service}) arrived from the website. ' +
               (f'It was routed to {owner.name}.' if owner else 'It is unassigned: any staff member can take it, or the Super Admin can assign it.'), None, None)
        send_service_request(lead)
        return Response({'reference': lead.ref}, status=201)
