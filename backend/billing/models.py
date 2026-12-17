import uuid

from django.conf import settings
from django.db import models

U = settings.AUTH_USER_MODEL


class Invoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    no = models.CharField(max_length=30, unique=True)
    client = models.ForeignKey('crm.Client', on_delete=models.PROTECT, related_name='invoices')
    matter = models.ForeignKey('matters.Matter', null=True, blank=True, on_delete=models.SET_NULL, related_name='invoices')
    issued = models.DateField()
    due = models.DateField()
    lines = models.JSONField(default=list)
    status = models.CharField(max_length=12, default='Issued')

    class Meta:
        ordering = ['-issued', '-no']


class Payment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='payments')
    client = models.ForeignKey('crm.Client', on_delete=models.PROTECT, related_name='+')
    matter = models.ForeignKey('matters.Matter', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    method = models.CharField(max_length=30)
    date = models.DateField()
    receipt_no = models.CharField(max_length=30, unique=True)
    by = models.ForeignKey(U, null=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        ordering = ['-date', '-receipt_no']


class Expense(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='expenses')
    description = models.CharField(max_length=300)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    date = models.DateField()
    billable = models.BooleanField(default=False)
    by = models.ForeignKey(U, null=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        ordering = ['-date']


class Quote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    no = models.CharField(max_length=30, unique=True)
    client = models.ForeignKey('crm.Client', on_delete=models.PROTECT, related_name='quotes')
    matter = models.ForeignKey('matters.Matter', null=True, blank=True, on_delete=models.SET_NULL, related_name='quotes')
    description = models.CharField(max_length=500, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=12, default='Sent')
    date = models.DateField()

    class Meta:
        ordering = ['-date', '-no']


class TimeEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='time_entries')
    user = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    date = models.DateField()
    hours = models.DecimalField(max_digits=6, decimal_places=2)
    description = models.CharField(max_length=500)
    rate = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    class Meta:
        ordering = ['-date']
