from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from common.errors import ApiError, fail
from common.notify import label, notify
from common.util import audit, clean, iso_date, next_seq, year
from crm.models import Client
from matters.access import check_matter_id, scope_by_matter

from .models import Expense, Invoice, Payment, Quote, TimeEntry

METHODS = ['Bank transfer', 'Mobile money', 'Cash', 'Cheque', 'Card']
MAX_MONEY = Decimal('999999999999')


def num(v):
    return float(v) if v is not None else 0


def money(v, field, allow_zero=False):
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError, TypeError):
        fail({field: 'Enter a valid amount.'})
    if not d.is_finite() or d < 0 or (d == 0 and not allow_zero) or d > MAX_MONEY:
        fail({field: 'Enter an amount greater than zero.'})
    return d.quantize(Decimal('0.01'))


def pdate(v, field, default=None, required=False):
    if not v:
        if required:
            fail({field: 'Choose a date.'})
        return default
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        fail({field: 'Enter a valid date.'})


def invoice_json(i):
    return {'id': str(i.id), 'no': i.no, 'clientId': str(i.client_id), 'matterId': str(i.matter_id) if i.matter_id else '', 'issued': iso_date(i.issued),
            'due': iso_date(i.due), 'lines': i.lines or [], 'status': i.status}


def payment_json(p):
    return {'id': str(p.id), 'invoiceId': str(p.invoice_id), 'clientId': str(p.client_id), 'matterId': str(p.matter_id) if p.matter_id else '',
            'amount': num(p.amount), 'method': p.method, 'date': iso_date(p.date), 'receiptNo': p.receipt_no, 'by': str(p.by_id) if p.by_id else None}


def expense_json(x):
    return {'id': str(x.id), 'matterId': str(x.matter_id), 'desc': x.description, 'amount': num(x.amount), 'date': iso_date(x.date), 'billable': x.billable,
            'by': str(x.by_id) if x.by_id else None}


def quote_json(q):
    return {'id': str(q.id), 'no': q.no, 'clientId': str(q.client_id), 'matterId': str(q.matter_id) if q.matter_id else '', 'desc': q.description,
            'amount': num(q.amount), 'status': q.status, 'date': iso_date(q.date)}


def time_json(t):
    return {'id': str(t.id), 'matterId': str(t.matter_id), 'userId': str(t.user_id) if t.user_id else None, 'date': iso_date(t.date), 'hours': num(t.hours), 'desc': t.description, 'rate': num(t.rate)}


def _client(v):
    try:
        c = Client.objects.filter(pk=v).first() if v else None
    except Exception:
        c = None
    if not c:
        fail({'clientId': 'Choose a client.'})
    return c


class InvoiceViewSet(ViewSet):
    perms = {'list': 'billing.read', 'create': 'billing.write', 'payments': 'billing.write', 'destroy': 'delete.any'}

    def list(self, request):
        return Response([invoice_json(i) for i in scope_by_matter(Invoice.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        e = {}
        desc = clean(p.get('desc'), 300)
        try:
            qty, rate = Decimal(str(p.get('qty'))), Decimal(str(p.get('rate')))
            if not (qty > 0 and rate >= 0 and qty < 100000 and rate <= MAX_MONEY):
                raise ValueError
        except (InvalidOperation, ValueError, TypeError):
            qty = rate = None
        if not desc or qty is None:
            e['desc'] = 'Add a description, a quantity above zero and a rate.'
        if not p.get('due'):
            e['due'] = 'Choose a due date.'
        try:
            client = _client(p.get('clientId'))
        except ApiError as ex:
            e.update(ex.fields or {})
            client = None
        if e:
            fail(e)
        due = pdate(p['due'], 'due')
        matter = check_matter_id(request.user, p.get('matterId'), required=False)
        with transaction.atomic():
            no = f'INV-{year()}-{next_seq("invoice"):04d}'
            inv = Invoice.objects.create(no=no, client=client, matter=matter, issued=date.today(), due=due, status='Issued',
                                         lines=[{'desc': desc, 'qty': float(qty), 'rate': float(rate)}])
        audit(request, 'invoice.create', 'invoice', no, no)
        return Response(invoice_json(inv), status=201)

    @transaction.atomic
    def destroy(self, request, pk=None):
        try:
            inv = scope_by_matter(Invoice.objects.all(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        n = inv.payments.count()
        if n and request.query_params.get('cascade') != '1':
            raise ApiError(f'This invoice has {n} payment(s). Deleting the invoice deletes them too.', 409, 'HAS_DEPENDENTS')
        inv.payments.all().delete()
        audit(request, 'invoice.delete', 'invoice', inv.no, inv.no)
        inv.delete()
        return Response(status=204)

    @transaction.atomic
    def payments(self, request, pk=None):
        try:
            inv = scope_by_matter(Invoice.objects.select_for_update(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        if inv.status == 'Cancelled':
            raise ApiError('This invoice is cancelled.', 409, 'CONFLICT')
        amt = money(request.data.get('amount'), 'amount')
        total = sum((Decimal(str(l['qty'])) * Decimal(str(l['rate'])) for l in inv.lines), Decimal('0'))
        paid = sum((p.amount for p in inv.payments.all()), Decimal('0'))
        bal = total - paid
        if amt > bal:
            fail({'amount': f'Amount is more than the balance of TZS {int(bal):,}.'})
        method = request.data.get('method') or 'Bank transfer'
        if method not in METHODS:
            fail({'method': 'Choose a payment method.'})
        rc = f'RCT-{year()}-{next_seq("receipt"):04d}'
        pay = Payment.objects.create(invoice=inv, client=inv.client, matter=inv.matter, amount=amt, method=method,
                                     date=pdate(request.data.get('date'), 'date', date.today()), receipt_no=rc, by=request.user)
        audit(request, 'payment.create', 'payment', rc, f'{rc} against {inv.no}')
        if inv.matter:
            notify(f'A payment was recorded on {label(inv.matter)}.', inv.matter, request.user)
        return Response({'receiptNo': rc, 'payment': payment_json(pay)}, status=201)


class PaymentViewSet(ViewSet):
    perms = {'list': 'billing.read', 'destroy': 'delete.any'}

    def destroy(self, request, pk=None):
        try:
            p = scope_by_matter(Payment.objects.all(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        audit(request, 'payment.delete', 'payment', p.receipt_no, p.receipt_no)
        p.delete()
        return Response(status=204)

    def list(self, request):
        return Response([payment_json(p) for p in scope_by_matter(Payment.objects.all(), request.user)])


class ExpenseViewSet(ViewSet):
    perms = {'list': ('billing.read', 'work.rw'), 'create': ('billing.write', 'work.rw'), 'destroy': 'delete.any'}

    def destroy(self, request, pk=None):
        try:
            o = scope_by_matter(Expense.objects.all(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        audit(request, 'expense.delete', 'expense', o.id, str(o.description)[:200])
        o.delete()
        return Response(status=204)

    def list(self, request):
        return Response([expense_json(x) for x in scope_by_matter(Expense.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        e = {}
        desc = clean(p.get('desc'), 300)
        if not desc:
            e['desc'] = 'Describe the expense.'
        try:
            amt = money(p.get('amount'), 'amount')
        except ApiError as ex:
            e['amount'] = 'Enter an amount.'
            amt = None
        if e:
            fail(e)
        matter = check_matter_id(request.user, p.get('matterId'))
        x = Expense.objects.create(matter=matter, description=desc, amount=amt, date=pdate(p.get('date'), 'date', date.today()),
                                   billable=p.get('billable') is True, by=request.user)
        audit(request, 'expense.create', 'expense', x.id, desc)
        return Response(expense_json(x), status=201)


class QuoteViewSet(ViewSet):
    perms = {'list': 'billing.read', 'create': 'billing.write', 'destroy': 'delete.any'}

    def destroy(self, request, pk=None):
        try:
            o = scope_by_matter(Quote.objects.all(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        audit(request, 'quote.delete', 'quote', o.id, str(o.no)[:200])
        o.delete()
        return Response(status=204)

    def list(self, request):
        return Response([quote_json(q) for q in scope_by_matter(Quote.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        try:
            client, amt = _client(p.get('clientId')), money(p.get('amount'), 'amount')
        except ApiError:
            fail({'amount': 'Choose a client and enter an amount.'})
        matter = check_matter_id(request.user, p.get('matterId'), required=False)
        with transaction.atomic():
            no = f'QT-{year()}-{next_seq("quote"):04d}'
            q = Quote.objects.create(no=no, client=client, matter=matter, description=clean(p.get('desc'), 500), amount=amt, status='Sent', date=date.today())
        audit(request, 'quote.create', 'quote', no, no)
        return Response(quote_json(q), status=201)


class TimeEntryViewSet(ViewSet):
    perms = {'list': ('billing.read', 'work.rw'), 'create': 'work.rw', 'destroy': 'delete.any'}

    def destroy(self, request, pk=None):
        try:
            o = scope_by_matter(TimeEntry.objects.all(), request.user).get(pk=pk)
        except Exception:
            raise ApiError('Not found.', 404, 'NOT_FOUND')
        audit(request, 'time.delete', 'time', o.id, str(o.description)[:200])
        o.delete()
        return Response(status=204)

    def list(self, request):
        return Response([time_json(t) for t in scope_by_matter(TimeEntry.objects.all(), request.user)])

    def create(self, request):
        p = request.data
        e = {}
        try:
            hours = Decimal(str(p.get('hours')))
            if not (hours > 0 and hours <= 24):
                raise ValueError
        except (InvalidOperation, ValueError, TypeError):
            hours = None
            e['hours'] = 'Enter hours between 0 and 24.'
        desc = clean(p.get('desc'), 500)
        if not desc:
            e['desc'] = 'Describe the work.'
        rate = Decimal('0')
        if p.get('rate') not in (None, ''):
            rate = money(p.get('rate'), 'rate', allow_zero=True)
        if e:
            fail(e)
        matter = check_matter_id(request.user, p.get('matterId'))
        t = TimeEntry.objects.create(matter=matter, user=request.user, date=pdate(p.get('date'), 'date', date.today()), hours=hours.quantize(Decimal('0.01')),
                                     description=desc, rate=rate)
        audit(request, 'time.create', 'time', t.id, f'{hours} h: {desc}')
        return Response(time_json(t), status=201)
