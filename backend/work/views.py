import re
from datetime import date

from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from accounts.models import User
from common.errors import ApiError, fail
from common.notify import label, notify
from common.util import audit, clean, iso_date
from matters.access import check_matter_id, get_matter, scope_by_matter

from .models import Deadline, Event, Message, Notice, PrivateNote, Task

PRIORITIES = ['Low', 'Normal', 'High', 'Urgent']
TASK_STATUSES = ['Open', 'In Progress', 'Done']
TIME_RE = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


def _uid(v):
    return str(v) if v else None


def task_json(t):
    return {'id': str(t.id), 'title': t.title, 'matterId': str(t.matter_id), 'assignee': _uid(t.assignee_id), 'priority': t.priority,
            'due': iso_date(t.due), 'status': t.status, 'subtasks': t.subtasks or [], 'comments': t.comments or []}


def event_json(e):
    return {'id': str(e.id), 'matterId': str(e.matter_id), 'kind': e.kind, 'court': e.court, 'caseNo': e.case_no, 'judge': e.judge, 'date': iso_date(e.date),
            'time': e.time, 'advocate': _uid(e.advocate_id), 'clerk': _uid(e.clerk_id), 'location': e.location, 'outcome': e.outcome,
            'nextDate': e.next_date, 'docs': e.docs, 'notes': e.notes}


def deadline_json(d):
    return {'id': str(d.id), 'matterId': str(d.matter_id), 'title': d.title, 'due': iso_date(d.due), 'owner': _uid(d.owner_id), 'status': d.status, 'desc': d.description}


def message_json(m):
    return {'id': str(m.id), 'matterId': str(m.matter_id), 'authorId': str(m.author_id) if m.author_id else None, 'body': m.body, 'at': m.at.isoformat(), 'internal': m.internal,
            'readBy': m.read_by or []}


def staff_or_none(v, field):
    if not v:
        return None
    try:
        u = User.objects.filter(pk=v, is_active=True).first()
    except Exception:
        u = None
    if not u:
        fail({field: 'Choose an active staff member.'})
    return u


def parse_date(v, field, required=False):
    if not v:
        if required:
            fail({field: 'Choose a date.'})
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        fail({field: 'Enter a valid date.'})


def get_child(model, user, pk):
    try:
        return scope_by_matter(model.objects.all(), user).get(pk=pk)
    except Exception:
        raise ApiError('Not found.', 404, 'NOT_FOUND')


class TaskViewSet(ViewSet):
    perms = {**{k: 'work.rw' for k in ('list', 'create', 'partial_update', 'add_subtask', 'toggle_subtask', 'add_comment')}, 'destroy': 'delete.any'}

    def list(self, request):
        return Response([task_json(t) for t in scope_by_matter(Task.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        title = clean(p.get('title'), 250)
        if not title:
            fail({'title': 'Enter a task title.'})
        matter = check_matter_id(request.user, p.get('matterId'))
        prio = p.get('priority') or 'Normal'
        if prio not in PRIORITIES:
            fail({'priority': 'Choose a priority.'})
        t = Task.objects.create(title=title, matter=matter, assignee=staff_or_none(p.get('assignee'), 'assignee') or request.user, priority=prio,
                                due=parse_date(p.get('due'), 'due'))
        audit(request, 'task.create', 'task', t.id, title)
        return Response(task_json(t), status=201)

    def partial_update(self, request, pk=None):
        t = get_child(Task, request.user, pk)
        p = request.data
        if 'status' in p:
            if p['status'] not in TASK_STATUSES:
                fail({'status': 'Choose a valid status.'})
            t.status = p['status']
        if 'priority' in p:
            if p['priority'] not in PRIORITIES:
                fail({'priority': 'Choose a priority.'})
            t.priority = p['priority']
        if 'due' in p:
            t.due = parse_date(p['due'], 'due')
        if 'assignee' in p:
            t.assignee = staff_or_none(p['assignee'], 'assignee')
        if 'title' in p:
            t.title = clean(p['title'], 250) or t.title
        t.save()
        audit(request, 'task.update', 'task', t.id, t.title)
        return Response(task_json(t))

    def destroy(self, request, pk=None):
        t = get_child(Task, request.user, pk)
        audit(request, 'task.delete', 'task', t.id, t.title)
        t.delete()
        return Response(status=204)

    def add_subtask(self, request, pk=None):
        t = get_child(Task, request.user, pk)
        text = clean(request.data.get('text'), 250)
        if not text:
            fail({'text': 'Describe the sub-task.'})
        t.subtasks = [*(t.subtasks or []), {'t': text, 'done': False}][:100]
        t.save(update_fields=['subtasks'])
        return Response(task_json(t), status=201)

    def toggle_subtask(self, request, pk=None, index=None):
        t = get_child(Task, request.user, pk)
        try:
            i = int(index)
            subs = list(t.subtasks or [])
            if i < 0:
                raise IndexError
            subs[i] = {**subs[i], 'done': not subs[i].get('done')}
        except (ValueError, IndexError):
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        t.subtasks = subs
        t.save(update_fields=['subtasks'])
        return Response(task_json(t))

    def add_comment(self, request, pk=None):
        t = get_child(Task, request.user, pk)
        text = clean(request.data.get('text'), 2000)
        if not text:
            fail({'text': 'Write a comment first.'})
        from django.utils import timezone
        t.comments = [*(t.comments or []), {'by': str(request.user.id), 'at': timezone.now().isoformat(), 't': text}][-200:]
        t.save(update_fields=['comments'])
        return Response(task_json(t), status=201)


class EventViewSet(ViewSet):
    perms = {**{k: 'work.rw' for k in ('list', 'create', 'partial_update')}, 'destroy': 'delete.any'}

    def list(self, request):
        return Response([event_json(e) for e in scope_by_matter(Event.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        e = {}
        d = None
        if not p.get('date'):
            e['date'] = 'Choose a date.'
        else:
            d = parse_date(p['date'], 'date')
        if not TIME_RE.match(str(p.get('time') or '')):
            e['time'] = 'Choose a time.'
        if e:
            fail(e)
        matter = check_matter_id(request.user, p.get('matterId'))
        ev = Event.objects.create(
            matter=matter, kind=clean(p.get('kind'), 30) or 'Hearing', court=clean(p.get('court'), 200), case_no=clean(p.get('caseNo'), 100),
            judge=clean(p.get('judge'), 120), date=d, time=p['time'], advocate=staff_or_none(p.get('advocate'), 'advocate'),
            clerk=staff_or_none(p.get('clerk'), 'clerk'), location=clean(p.get('location'), 200), docs=clean(p.get('docs'), 500), notes=clean(p.get('notes'), 2000))
        audit(request, 'event.create', 'event', ev.id, f'{ev.kind} on {ev.date}')
        notify(f'{ev.kind} scheduled on {label(matter)} for {ev.date.strftime("%d %b %Y")} at {ev.time}.', matter, request.user)
        return Response(event_json(ev), status=201)

    def destroy(self, request, pk=None):
        ev = get_child(Event, request.user, pk)
        audit(request, 'event.delete', 'event', ev.id, f'{ev.kind} on {ev.date}')
        ev.delete()
        return Response(status=204)

    def partial_update(self, request, pk=None):
        ev = get_child(Event, request.user, pk)
        p = request.data
        if 'outcome' in p:
            ev.outcome = clean(p['outcome'], 2000)
        if 'nextDate' in p:
            nd = clean(p['nextDate'], 10)
            if nd:
                parse_date(nd, 'nextDate')
            ev.next_date = nd
        if 'date' in p:
            ev.date = parse_date(p['date'], 'date', True)
        if 'time' in p:
            if not TIME_RE.match(str(p['time'])):
                fail({'time': 'Choose a time.'})
            ev.time = p['time']
        if 'location' in p:
            ev.location = clean(p['location'], 200)
        if 'notes' in p:
            ev.notes = clean(p['notes'], 2000)
        ev.save()
        audit(request, 'event.update', 'event', ev.id, f'{ev.kind} on {ev.date}')
        return Response(event_json(ev))


class DeadlineViewSet(ViewSet):
    perms = {**{k: 'work.rw' for k in ('list', 'create', 'partial_update')}, 'destroy': 'delete.any'}

    def list(self, request):
        return Response([deadline_json(d) for d in scope_by_matter(Deadline.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        e = {}
        title = clean(p.get('title'), 250)
        if not title:
            e['title'] = 'Describe the deadline.'
        if not p.get('due'):
            e['due'] = 'Choose the due date.'
        if e:
            fail(e)
        due = parse_date(p['due'], 'due')
        matter = check_matter_id(request.user, p.get('matterId'))
        d = Deadline.objects.create(matter=matter, title=title, due=due, owner=staff_or_none(p.get('owner'), 'owner') or request.user, status='Open',
                                    description=clean(p.get('desc'), 2000))
        audit(request, 'deadline.create', 'deadline', d.id, title)
        return Response(deadline_json(d), status=201)

    def destroy(self, request, pk=None):
        d = get_child(Deadline, request.user, pk)
        audit(request, 'deadline.delete', 'deadline', d.id, d.title)
        d.delete()
        return Response(status=204)

    def partial_update(self, request, pk=None):
        d = get_child(Deadline, request.user, pk)
        p = request.data
        if 'status' in p:
            if p['status'] not in ('Open', 'Done'):
                fail({'status': 'Choose a valid status.'})
            d.status = p['status']
        if 'due' in p:
            d.due = parse_date(p['due'], 'due', True)
        if 'title' in p:
            d.title = clean(p['title'], 250) or d.title
        if 'owner' in p:
            d.owner = staff_or_none(p['owner'], 'owner')
        d.save()
        audit(request, 'deadline.update', 'deadline', d.id, f'{d.title}: {d.status}')
        return Response(deadline_json(d))


class MessageViewSet(ViewSet):
    perms = {'list': 'comms.rw', 'create': 'comms.rw', 'mark_read': 'comms.rw', 'destroy': 'delete.any'}

    def list(self, request):
        return Response([message_json(m) for m in scope_by_matter(Message.objects.all(), request.user)])

    def create(self, request):
        body = clean(request.data.get('body'), 4000)
        if not body:
            fail({'body': 'Write a message first.'})
        matter = check_matter_id(request.user, request.data.get('matterId'))
        m = Message.objects.create(matter=matter, author=request.user, body=body, internal=request.data.get('internal') is not False,
                                   read_by=[str(request.user.id)])
        audit(request, 'message.create', 'message', m.id, f'Message on {matter.ref or matter.title}')
        return Response(message_json(m), status=201)

    def destroy(self, request, pk=None):
        m = get_child(Message, request.user, pk)
        audit(request, 'message.delete', 'message', m.id, 'Matter message deleted')
        m.delete()
        return Response(status=204)

    def mark_read(self, request, pk=None):
        matter = get_matter(request.user, pk)
        uid = str(request.user.id)
        for m in Message.objects.filter(matter=matter):
            if uid not in (m.read_by or []):
                m.read_by = [*(m.read_by or []), uid]
                m.save(update_fields=['read_by'])
        return Response(status=204)


# ---------- Firm feed (announcements, direct messages, system lines) ----------
def _visible_notices(user):
    from django.db.models import Q
    return Notice.objects.filter(Q(recipient__isnull=True) | Q(recipient=user) | Q(author=user)).select_related('matter', 'author')


def notice_json(n):
    return {'id': str(n.id), 'kind': n.kind, 'authorId': str(n.author_id) if n.author_id else None, 'authorName': n.author.name if n.author_id else n.author_name,
            'recipientId': str(n.recipient_id) if n.recipient_id else None, 'matterId': str(n.matter_id) if n.matter_id else None,
            'matterRef': n.matter.ref if n.matter_id else '', 'matterTitle': n.matter.title if n.matter_id else '', 'body': n.body, 'at': n.created_at.isoformat(),
            'readBy': n.read_by or []}


class NoticeViewSet(ViewSet):
    perms = {'list': 'feed.rw', 'create': 'feed.rw', 'mark_read': 'feed.rw', 'destroy': 'feed.rw'}

    def list(self, request):
        try:
            limit = max(1, min(int(request.query_params.get('limit', 300)), 500))
        except ValueError:
            limit = 300
        return Response([notice_json(n) for n in _visible_notices(request.user)[:limit]])

    def create(self, request):
        from matters.models import Matter
        p = request.data if isinstance(request.data, dict) else {}
        body = clean(p.get('body'), 2000)
        if not body:
            fail({'body': 'Write a message first.'})
        recipient = None
        if p.get('recipientId'):
            try:
                recipient = User.objects.filter(pk=p['recipientId'], is_active=True).exclude(pk=request.user.pk).first()
            except Exception:
                recipient = None
            if not recipient:
                fail({'recipientId': 'Choose an active colleague.'})
        matter = None
        if p.get('matterId'):
            try:
                matter = Matter.objects.filter(pk=p['matterId']).first()
            except Exception:
                matter = None
        n = Notice.objects.create(kind='direct' if recipient else 'announcement', author=request.user, author_name=request.user.name, recipient=recipient,
                                  matter=matter, body=body, read_by=[str(request.user.id)])
        if not recipient:
            audit(request, 'notice.create', 'notice', n.id, body[:100])
        return Response(notice_json(n), status=201)

    def mark_read(self, request):
        uid = str(request.user.id)
        ids = request.data.get('ids') if isinstance(request.data, dict) else None
        qs = _visible_notices(request.user)
        if request.data.get('all') is not True:
            if not isinstance(ids, list):
                fail({'ids': 'Provide the notices to mark as read.'})
            qs = qs.filter(pk__in=[i for i in ids[:500] if isinstance(i, str)])
        for n in qs.exclude(read_by__contains=[uid])[:500]:
            n.read_by = [*(n.read_by or []), uid]
            n.save(update_fields=['read_by'])
        return Response(status=204)

    def destroy(self, request, pk=None):
        try:
            n = _visible_notices(request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        if request.user.role != 'superadmin' and not (n.author_id == request.user.id and n.kind != 'system'):
            raise ApiError('Only the Super Admin or the author can delete this.', 403, 'FORBIDDEN')
        audit(request, 'notice.delete', 'notice', n.id, n.body[:100])
        n.delete()
        return Response(status=204)


def note_json(n):
    return {'id': str(n.id), 'title': n.title, 'body': n.body, 'updatedAt': n.updated_at.isoformat()}


class PrivateNoteViewSet(ViewSet):
    perms = {k: 'feed.rw' for k in ('list', 'create', 'partial_update', 'destroy')}

    def _mine(self, request, pk):
        try:
            return PrivateNote.objects.get(pk=pk, user=request.user)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')

    def list(self, request):
        return Response([note_json(n) for n in PrivateNote.objects.filter(user=request.user)[:200]])

    def create(self, request):
        title, body = clean(request.data.get('title'), 120), clean(request.data.get('body'), 8000)
        if not (title or body):
            fail({'body': 'Write something first.'})
        return Response(note_json(PrivateNote.objects.create(user=request.user, title=title, body=body)), status=201)

    def partial_update(self, request, pk=None):
        n = self._mine(request, pk)
        if 'title' in request.data:
            n.title = clean(request.data['title'], 120)
        if 'body' in request.data:
            n.body = clean(request.data['body'], 8000)
        n.save()
        return Response(note_json(n))

    def destroy(self, request, pk=None):
        self._mine(request, pk).delete()
        return Response(status=204)
