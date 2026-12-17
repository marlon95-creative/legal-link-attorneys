from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from accounts.models import User
from common.errors import ApiError, fail
from common.notify import label, notify
from common.permissions import has_perm
from common.util import audit, clean, iso_date, next_seq, year
from crm.conflicts import run_conflict_check
from crm.models import Client

from .access import get_matter, visible_matters
from .models import CourtOrder, Matter, Proceeding

MATTER_TYPES = {'Litigation': 'LIT', 'Mortgage / Conveyancing': 'MTG', 'Corporate & Commercial': 'COM', 'Land & Property': 'LND',
                'Family & Succession': 'FAM', 'Employment & Labour': 'EMP', 'Notarial Services': 'NOT'}
MORTGAGE_TYPE = 'Mortgage / Conveyancing'
STATUSES = ['Conflict Check', 'Consultation', 'Engagement', 'Active', 'Hearing', 'Judgment', 'Appeal', 'Closed']
PRIORITIES = ['Low', 'Normal', 'High', 'Urgent']
MORTGAGE_KEYS = {'borrower', 'lender', 'idNumber', 'tin', 'contacts', 'signatories', 'propAddress', 'plot', 'block', 'titleNo', 'registry', 'tenure',
                 'owner', 'propDesc', 'valuation', 'valuationDate', 'facility', 'currency', 'interest', 'term', 'purpose', 'securityType',
                 'encumbrances', 'guarantors', 'consents', 'titleSearch', 'drafting', 'witnessing', 'stampDuty', 'lodgement', 'regRef',
                 'conditions', 'stage', 'expected', 'instructions', 'feesStatus', 'nextAction', 'nextDeadline'}


def matter_json(m):
    return {'id': str(m.id), 'ref': m.ref, 'title': m.title, 'type': m.type, 'clientId': str(m.client_id), 'status': m.status, 'priority': m.priority,
            'court': m.court, 'externalNo': m.external_no, 'desc': m.description, 'lead': str(m.lead_id) if m.lead_id else None,
            'team': m.team or [], 'grants': m.grants or [], 'parties': m.parties or [], 'received': iso_date(m.received), 'billing': m.billing,
            'notes': m.notes or [], 'createdAt': iso_date(m.created_at), 'mortgage': m.mortgage, 'approval': m.approval or {'state': 'NotRequired'},
            'conflict': m.conflict or {'hits': [], 'decision': ''}, 'expected': m.expected, 'judges': m.judges or [], 'decision': m.decision or {}}


def finalise(m):
    """Give an approved/non-conflicting matter its reference and the standard opening tasks and review deadline."""
    from work.models import Deadline, Task
    m.ref = f'LLA-{year()}-{MATTER_TYPES.get(m.type, "GEN")}-{next_seq("matter"):05d}'
    today = date.today()
    def mk(title, days, prio='Normal'):
        Task.objects.create(title=title, matter=m, assignee=m.lead, priority=prio, due=today + timedelta(days=days), status='Open')
    mk('Send engagement letter and confirm instructions', 2, 'High')
    mk('Collect initial documents from client', 5)
    if m.type == MORTGAGE_TYPE:
        mk('Obtain title search and confirm title number', 7, 'High')
    Deadline.objects.create(matter=m, title='Initial case review', due=today + timedelta(days=14), owner=m.lead, status='Open',
                            description='Standard first review created on case opening.')


def _staff_ids(values):
    ids = [str(v) for v in values if v]
    found = {str(u) for u in User.objects.filter(pk__in=[i for i in ids if _is_uuid(i)], is_active=True).values_list('id', flat=True)}
    if len(found) != len(set(ids)):
        fail({'team': 'Choose active staff members only.'})
    return ids


def _is_uuid(v):
    import uuid
    try:
        uuid.UUID(str(v))
        return True
    except ValueError:
        return False


def _date_or_none(v, field):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        fail({field: 'Enter a valid date.'})


def _judges(v, e):
    out = []
    if not isinstance(v, list) or len(v) > 12:
        e['judges'] = 'Provide up to 12 judges or magistrates.'
        return None
    for x in v:
        name = clean(x.get('name') if isinstance(x, dict) else '', 120)
        if name:
            out.append({'name': name, 'role': clean(x.get('role'), 60) or 'Judge'})
    return out


def _decision(v, e):
    if not v:
        return {}
    if not isinstance(v, dict):
        e['decision'] = 'Invalid decision.'
        return None
    text, outcome = clean(v.get('text'), 4000), clean(v.get('outcome'), 80)
    if not (text or outcome):
        e['decision'] = 'Enter the outcome or the text of the decision.'
        return None
    d = clean(v.get('date'), 10)
    if d and _date_or_none(d, 'decision') is None:
        return None
    return {'outcome': outcome, 'text': text, 'date': d, 'court': clean(v.get('court'), 200)}


def _parties(v, e):
    if not isinstance(v, list) or len(v) > 30:
        e['parties'] = 'Provide up to 30 parties.'
        return None
    return [{'role': clean(x.get('role'), 60) or 'Party', 'name': clean(x.get('name'), 200)} for x in v if isinstance(x, dict) and clean(x.get('name'))]


def _team(v, m, e):
    if not isinstance(v, list) or len(v) > 40:
        e['team'] = 'Provide the staff on this case.'
        return None
    ids = _staff_ids(([str(m.lead_id)] if m.lead_id else []) + [str(x) for x in v])
    return list(dict.fromkeys(ids))


class MatterViewSet(ViewSet):
    perms = {'list': 'matters.read', 'retrieve': 'matters.read', 'create': 'case.open', 'approve': 'case.approve', 'partial_update': 'matters.update',
             'mortgage': 'matters.update', 'grants': 'matters.grant', 'notes': 'matters.update', 'destroy': 'delete.any', 'delete_note': 'delete.any'}

    def list(self, request):
        return Response([matter_json(m) for m in visible_matters(request.user)])

    def retrieve(self, request, pk=None):
        return Response(matter_json(get_matter(request.user, pk)))

    @transaction.atomic
    def create(self, request):
        p = request.data if isinstance(request.data, dict) else {}
        e = {}
        title = clean(p.get('title'), 250)
        if len(title) < 3:
            e['title'] = 'Enter a case title.'
        mtype = p.get('type')
        if mtype not in MATTER_TYPES:
            e['type'] = 'Choose a case type.'
        client = None
        if not _is_uuid(p.get('clientId')) or not (client := Client.objects.filter(pk=p.get('clientId')).first()):
            e['clientId'] = 'Choose a client.'
        priority = p.get('priority') or 'Normal'
        if priority not in PRIORITIES:
            e['priority'] = 'Choose a priority.'
        lead = User.objects.filter(pk=p.get('lead'), is_active=True).first() if _is_uuid(p.get('lead')) else None
        if not lead:
            e['lead'] = 'Choose the responsible lawyer.'
        parties = []
        for x in (p.get('parties') or [])[:30]:
            if isinstance(x, dict) and clean(x.get('name')):
                parties.append({'role': clean(x.get('role'), 60) or 'Party', 'name': clean(x.get('name'), 200)})
        if e:
            fail(e)
        team_in = p.get('team') or []
        team_in = [team_in] if isinstance(team_in, str) else list(team_in)
        team = list(dict.fromkeys(_staff_ids([str(lead.id), *team_in])))
        received = _date_or_none(p.get('received'), 'received') or date.today()
        names = [client.name, *[x['name'] for x in parties]]
        hits = run_conflict_check(names, client.id)
        needs_approval = bool(hits) and not has_perm(request.user, 'case.approve')
        note = clean(p.get('conflictNote'), 1000)
        if hits and not needs_approval and not note:
            fail({'conflictNote': 'Potential conflicts were found. Record how you reviewed them.'})
        decision = 'No conflicts found' if not hits else 'Flagged for Super Admin review' if needs_approval else f'Reviewed and cleared by {request.user.name}'
        notes = [{'by': str(request.user.id), 'at': timezone.now().isoformat(), 't': clean(p.get('notes'), 2000)}] if clean(p.get('notes')) else []
        m = Matter(title=title, type=mtype, client=client, status='Conflict Check' if needs_approval else 'Active', priority=priority,
                   court=clean(p.get('court'), 200), external_no=clean(p.get('externalNo'), 100), description=clean(p.get('desc'), 4000), lead=lead,
                   team=team, grants=[], parties=parties, received=received, billing=clean(p.get('billing'), 40), notes=notes,
                   mortgage={'stage': 'Instructions', 'nextAction': clean(p.get('nextAction'), 300)} if mtype == MORTGAGE_TYPE else None,
                   approval={'state': 'Pending' if needs_approval else 'NotRequired'},
                   conflict={'hits': hits, 'decision': decision, 'note': note}, expected=clean(p.get('expected'), 20))
        m.save()
        if not needs_approval:
            finalise(m)
            m.save()
        lead_id = p.get('leadId')
        if _is_uuid(lead_id):
            from crm.models import Lead
            ld = Lead.objects.filter(pk=lead_id).first()
            if ld:
                ld.stage, ld.matter_id = 'Matter Creation', m.id
                ld.save(update_fields=['stage', 'matter_id'])
        audit(request, 'matter.create', 'matter', m.id, f'{m.title}{" (awaiting Super Admin approval)" if needs_approval else ""}')
        if needs_approval:
            notify(f'New case "{m.title}" opened by {request.user.name}; it is waiting for a conflict-of-interest review.', m, request.user)
        else:
            notify(f'New case {label(m)} opened by {request.user.name}. Lead: {lead.name}.', m, request.user)
        return Response({'id': str(m.id), 'ref': m.ref, 'pending': needs_approval}, status=201)

    @transaction.atomic
    def approve(self, request, pk=None):
        m = get_matter(request.user, pk)
        if (m.approval or {}).get('state') != 'Pending':
            raise ApiError('This case is not awaiting approval.', 409, 'CONFLICT')
        m.approval = {'state': 'Approved', 'by': str(request.user.id), 'at': timezone.now().isoformat()}
        m.status = 'Active'
        m.conflict = {**(m.conflict or {}), 'decision': f'Approved by {request.user.name}'}
        finalise(m)
        m.save()
        audit(request, 'matter.approve', 'matter', m.id, 'Conflict review approved')
        notify(f'Conflict review approved for {label(m)}. The case is now active.', m, request.user)
        return Response(matter_json(m))

    def partial_update(self, request, pk=None):
        m = get_matter(request.user, pk)
        p = request.data if isinstance(request.data, dict) else {}
        e = {}
        if 'status' in p:
            if p['status'] not in STATUSES:
                e['status'] = 'Choose a valid status.'
            elif (m.approval or {}).get('state') == 'Pending':
                raise ApiError('Approve the conflict review before changing the status.', 409, 'CONFLICT')
        if 'priority' in p and p['priority'] not in PRIORITIES:
            e['priority'] = 'Choose a valid priority.'
        if 'title' in p and len(clean(p['title'], 250)) < 3:
            e['title'] = 'Enter a case title.'
        judges = decision = parties = team = None
        if 'judges' in p:
            judges = _judges(p['judges'], e)
        if 'decision' in p:
            decision = _decision(p['decision'], e)
        if 'parties' in p:
            parties = _parties(p['parties'], e)
        if 'team' in p:
            team = _team(p['team'], m, e)
        if e:
            fail(e)
        notes, old_status = [], m.status
        for key, attr, limit in (('status', 'status', 30), ('priority', 'priority', 10), ('court', 'court', 200), ('externalNo', 'external_no', 100),
                                 ('desc', 'description', 4000), ('billing', 'billing', 40), ('expected', 'expected', 20), ('title', 'title', 250)):
            if key in p:
                setattr(m, attr, clean(p[key], limit))
                notes.append(key)
        for key, attr, val in (('judges', 'judges', judges), ('decision', 'decision', decision), ('parties', 'parties', parties), ('team', 'team', team)):
            if val is not None:
                setattr(m, attr, val)
                notes.append(key)
        m.save()
        audit(request, 'matter.update', 'matter', m.id, 'Updated: ' + ', '.join(notes) if notes else 'No changes')
        if m.status != old_status:
            notify(f'{label(m)} moved from {old_status} to {m.status} by {request.user.name}.', m, request.user)
        if decision is not None and decision:
            notify(f'The court\'s decision was recorded on {label(m)}: {decision.get("outcome") or "decision"}.', m, request.user)
        return Response(matter_json(m))

    def mortgage(self, request, pk=None):
        m = get_matter(request.user, pk)
        if m.type != MORTGAGE_TYPE:
            raise ApiError('Mortgage particulars apply to mortgage matters only.', 409, 'CONFLICT')
        p = request.data
        if not isinstance(p, dict) or len(p) > 60:
            fail({'form': 'Invalid mortgage details.'})
        unknown = [k for k in p if k not in MORTGAGE_KEYS]
        if unknown:
            fail({'form': 'Unknown field: ' + ', '.join(unknown[:3])})
        merged = dict(m.mortgage or {})
        for k, v in p.items():
            if not isinstance(v, (str, int, float)) and v is not None:
                fail({k: 'Invalid value.'})
            merged[k] = clean(v, 2000)
        m.mortgage = merged
        m.save(update_fields=['mortgage'])
        audit(request, 'mortgage.update', 'matter', m.id, 'Mortgage particulars saved')
        return Response(matter_json(m))

    def grants(self, request, pk=None):
        m = get_matter(request.user, pk)
        uid = str(request.data.get('userId', ''))
        target = User.objects.filter(pk=uid, is_active=True).first() if _is_uuid(uid) else None
        if not target:
            fail({'userId': 'Choose a staff member.'})
        on = request.data.get('on') is True
        grants = [g for g in (m.grants or []) if g != uid]
        if on:
            grants.append(uid)
        m.grants = grants
        m.save(update_fields=['grants'])
        audit(request, 'permission.change', 'matter', m.id, f'{"Granted" if on else "Revoked"} access for {target.name}')
        return Response(matter_json(m))

    def notes(self, request, pk=None):
        m = get_matter(request.user, pk)
        text = clean(request.data.get('text'), 2000)
        if not text:
            fail({'text': 'Write a note first.'})
        m.notes = [{'by': str(request.user.id), 'at': timezone.now().isoformat(), 't': text}, *(m.notes or [])][:500]
        m.save(update_fields=['notes'])
        audit(request, 'matter.note', 'matter', m.id, 'Note added')
        return Response(matter_json(m), status=201)

    @transaction.atomic
    def destroy(self, request, pk=None):
        """Super Admin only. Removes the case with its tasks, hearings, documents (files too), messages and entries.
        Invoices, payments and quotes already issued for it are kept as financial records, unlinked from the case."""
        from .services import purge_matter
        m = get_matter(request.user, pk)
        what = f'{m.ref or "pending"} {m.title}'
        purge_matter(m)
        audit(request, 'matter.delete', 'matter', pk, what)
        notify(f'Case {what} was removed from the firm records.', None, request.user)
        return Response(status=204)

    def delete_note(self, request, pk=None, index=None):
        m = get_matter(request.user, pk)
        try:
            i = int(index)
            notes = list(m.notes or [])
            if i < 0:
                raise IndexError
            del notes[i]
        except (ValueError, IndexError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        m.notes = notes
        m.save(update_fields=['notes'])
        audit(request, 'matter.note_delete', 'matter', m.id, 'Note deleted')
        return Response(matter_json(m))


# ---------- Court orders and the running record of proceedings ----------
def order_json(o):
    return {'id': str(o.id), 'matterId': str(o.matter_id), 'date': iso_date(o.date), 'title': o.title, 'details': o.details, 'issuedBy': o.issued_by,
            'due': iso_date(o.due), 'by': str(o.by_id) if o.by_id else None}


def proceeding_json(x):
    return {'id': str(x.id), 'matterId': str(x.matter_id), 'date': iso_date(x.date), 'stage': x.stage, 'summary': x.summary, 'nextStep': x.next_step,
            'nextDate': iso_date(x.next_date), 'by': str(x.by_id) if x.by_id else None}


def _child(model, user, pk):
    from .access import scope_by_matter
    try:
        return scope_by_matter(model.objects.all(), user).get(pk=pk)
    except Exception:
        raise ApiError('Not found.', 404, 'NOT_FOUND')


class OrderViewSet(ViewSet):
    perms = {'list': 'matters.read', 'create': 'matters.update', 'partial_update': 'matters.update', 'destroy': 'delete.any'}

    def list(self, request):
        from .access import scope_by_matter
        return Response([order_json(o) for o in scope_by_matter(CourtOrder.objects.all(), request.user)])

    def create(self, request):
        p = request.data if isinstance(request.data, dict) else {}
        m = get_matter(request.user, p.get('matterId'))
        title, d = clean(p.get('title'), 250), _date_or_none(p.get('date'), 'date')
        e = {}
        if not title:
            e['title'] = 'Enter what the court ordered.'
        if not d:
            e['date'] = 'Choose the date of the order.'
        due = _date_or_none(p.get('due'), 'due')
        if e:
            fail(e)
        o = CourtOrder.objects.create(matter=m, date=d, title=title, details=clean(p.get('details'), 4000), issued_by=clean(p.get('issuedBy'), 120), due=due, by=request.user)
        audit(request, 'order.create', 'order', o.id, f'{label(m)}: {title}')
        notify(f'A court order was recorded on {label(m)}: {title}.', m, request.user)
        return Response(order_json(o), status=201)

    def partial_update(self, request, pk=None):
        o = _child(CourtOrder, request.user, pk)
        p = request.data if isinstance(request.data, dict) else {}
        if 'title' in p:
            o.title = clean(p['title'], 250) or o.title
        if 'details' in p:
            o.details = clean(p['details'], 4000)
        if 'issuedBy' in p:
            o.issued_by = clean(p['issuedBy'], 120)
        if 'date' in p:
            o.date = _date_or_none(p['date'], 'date') or o.date
        if 'due' in p:
            o.due = _date_or_none(p['due'], 'due')
        o.save()
        audit(request, 'order.update', 'order', o.id, o.title)
        return Response(order_json(o))

    def destroy(self, request, pk=None):
        o = _child(CourtOrder, request.user, pk)
        audit(request, 'order.delete', 'order', o.id, o.title)
        o.delete()
        return Response(status=204)


class ProceedingViewSet(ViewSet):
    perms = {'list': 'matters.read', 'create': 'matters.update', 'partial_update': 'matters.update', 'destroy': 'delete.any'}

    def list(self, request):
        from .access import scope_by_matter
        return Response([proceeding_json(x) for x in scope_by_matter(Proceeding.objects.all(), request.user)])

    def create(self, request):
        p = request.data if isinstance(request.data, dict) else {}
        m = get_matter(request.user, p.get('matterId'))
        stage, summary, d = clean(p.get('stage'), 80), clean(p.get('summary'), 4000), _date_or_none(p.get('date'), 'date')
        e = {}
        if not stage:
            e['stage'] = 'Enter the stage (for example Mention, Hearing, Ruling).'
        if not summary:
            e['summary'] = 'Write what happened.'
        if not d:
            e['date'] = 'Choose the date.'
        nd = _date_or_none(p.get('nextDate'), 'nextDate')
        if e:
            fail(e)
        x = Proceeding.objects.create(matter=m, date=d, stage=stage, summary=summary, next_step=clean(p.get('nextStep'), 300), next_date=nd, by=request.user)
        audit(request, 'proceeding.create', 'proceeding', x.id, f'{label(m)}: {stage}')
        notify(f'Proceeding recorded on {label(m)}: {stage}.', m, request.user)
        return Response(proceeding_json(x), status=201)

    def partial_update(self, request, pk=None):
        x = _child(Proceeding, request.user, pk)
        p = request.data if isinstance(request.data, dict) else {}
        if 'stage' in p:
            x.stage = clean(p['stage'], 80) or x.stage
        if 'summary' in p:
            x.summary = clean(p['summary'], 4000) or x.summary
        if 'nextStep' in p:
            x.next_step = clean(p['nextStep'], 300)
        if 'nextDate' in p:
            x.next_date = _date_or_none(p['nextDate'], 'nextDate')
        if 'date' in p:
            x.date = _date_or_none(p['date'], 'date') or x.date
        x.save()
        audit(request, 'proceeding.update', 'proceeding', x.id, x.stage)
        return Response(proceeding_json(x))

    def destroy(self, request, pk=None):
        x = _child(Proceeding, request.user, pk)
        audit(request, 'proceeding.delete', 'proceeding', x.id, x.stage)
        x.delete()
        return Response(status=204)


# ---------- Case tracker: one brief, read-only card per registered case, visible to every staff member ----------
class CaseTrackerView(APIView):
    """Shows each case in a fixed order: parties, nature, lawyers/advocates, judges, billing and payments, documents,
    court orders, the court's decision, proceedings. It gives every staff member a glimpse of every case so work does not
    overlap, but only summaries: no document contents, no notes, no client messages. `canOpen` says whether the caller is on
    the case team (or Super Admin) and may open the full workspace."""
    perms = {'get': 'matters.read'}

    def get(self, request):
        from collections import defaultdict
        from decimal import Decimal

        from billing.models import Invoice, Payment
        from documents.models import Document
        from work.models import Event

        user = request.user
        matters = list(Matter.objects.select_related('client').all())
        ids = [m.id for m in matters]
        staff = {str(u.id): u for u in User.objects.all()}
        mine = {m.id for m in visible_matters(user)}

        inv_by, pay_by, doc_by, ord_by, pro_by, ev_by = (defaultdict(list) for _ in range(6))
        paid_by_invoice = defaultdict(Decimal)
        for p in Payment.objects.filter(matter_id__in=ids):
            pay_by[p.matter_id].append(p)
        from django.db.models import Sum
        for row in Payment.objects.values('invoice_id').annotate(t=Sum('amount')):
            paid_by_invoice[row['invoice_id']] = row['t']
        for i in Invoice.objects.filter(matter_id__in=ids):
            inv_by[i.matter_id].append(i)
        for d in Document.objects.filter(matter_id__in=ids).only('id', 'matter_id', 'name', 'folder', 'status', 'updated_at', 'versions', 'generated'):
            doc_by[d.matter_id].append(d)
        for o in CourtOrder.objects.filter(matter_id__in=ids):
            ord_by[o.matter_id].append(o)
        for x in Proceeding.objects.filter(matter_id__in=ids):
            pro_by[x.matter_id].append(x)
        today = date.today()
        for ev in Event.objects.filter(matter_id__in=ids):
            ev_by[ev.matter_id].append(ev)

        out = []
        for m in matters:
            invoices = []
            billed = Decimal('0')
            for i in inv_by[m.id]:
                total = sum((Decimal(str(l['qty'])) * Decimal(str(l['rate'])) for l in i.lines or []), Decimal('0'))
                if i.status != 'Cancelled':
                    billed += total
                invoices.append({'no': i.no, 'issued': iso_date(i.issued), 'due': iso_date(i.due), 'status': i.status, 'total': float(total),
                                 'paid': float(paid_by_invoice[i.id])})
            payments = [{'receiptNo': p.receipt_no, 'date': iso_date(p.date), 'amount': float(p.amount), 'method': p.method} for p in pay_by[m.id]]
            paid = sum((Decimal(str(p['amount'])) for p in payments), Decimal('0'))
            judges = list(m.judges or [])
            known = {j['name'].lower() for j in judges}
            events = sorted(ev_by[m.id], key=lambda e: (e.date, e.time))
            for ev in events:
                if ev.judge and ev.judge.lower() not in known:
                    known.add(ev.judge.lower())
                    judges.append({'name': ev.judge, 'role': 'Judge at hearing'})
            upcoming = next((e for e in events if e.date >= today and not e.outcome), None)
            parties = [{'role': 'Client', 'name': m.client.name}, *(m.parties or [])]
            lawyers = []
            for uid in dict.fromkeys(([str(m.lead_id)] if m.lead_id else []) + [str(x) for x in (m.team or [])]):
                u = staff.get(uid)
                if u and u.is_active:
                    lawyers.append({'id': uid, 'name': u.name, 'title': u.title, 'email': u.email, 'phone': u.phone, 'lead': uid == str(m.lead_id)})
            out.append({
                'id': str(m.id), 'ref': m.ref, 'title': m.title, 'status': m.status, 'priority': m.priority, 'openedAt': iso_date(m.created_at),
                'pending': (m.approval or {}).get('state') == 'Pending', 'canOpen': m.id in mine,
                'parties': parties,
                'nature': {'type': m.type, 'court': m.court, 'externalNo': m.external_no, 'summary': (m.description or '')[:400]},
                'lawyers': lawyers, 'judges': judges,
                'billing': {'billed': float(billed), 'paid': float(paid), 'balance': float(billed - paid), 'invoices': invoices, 'payments': payments},
                'documents': [{'id': str(d.id), 'name': d.name, 'folder': d.folder, 'status': d.status, 'updatedAt': iso_date(d.updated_at), 'versions': len(d.versions or []),
                               'generated': d.generated} for d in sorted(doc_by[m.id], key=lambda d: d.updated_at, reverse=True)],
                'orders': [{'id': str(o.id), 'date': iso_date(o.date), 'title': o.title, 'details': o.details, 'issuedBy': o.issued_by, 'due': iso_date(o.due)} for o in ord_by[m.id]],
                'decision': m.decision or {},
                'proceedings': [{'id': str(x.id), 'date': iso_date(x.date), 'stage': x.stage, 'summary': x.summary, 'nextStep': x.next_step, 'nextDate': iso_date(x.next_date)}
                                for x in pro_by[m.id]],
                'nextHearing': {'date': iso_date(upcoming.date), 'time': upcoming.time, 'kind': upcoming.kind, 'court': upcoming.court} if upcoming else None,
            })
        out.sort(key=lambda c: c['openedAt'], reverse=True)
        out.sort(key=lambda c: c['status'] == 'Closed')  # stable: open cases first, newest first within each group
        return Response(out)
