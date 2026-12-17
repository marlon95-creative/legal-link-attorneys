import uuid

from django.conf import settings
from django.db import models


class Matter(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ref = models.CharField(max_length=40, unique=True, null=True, blank=True)
    title = models.CharField(max_length=250)
    type = models.CharField(max_length=60)
    client = models.ForeignKey('crm.Client', on_delete=models.PROTECT, related_name='matters')
    status = models.CharField(max_length=30, default='Active')
    priority = models.CharField(max_length=10, default='Normal')
    court = models.CharField(max_length=200, blank=True)
    external_no = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    lead = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    team = models.JSONField(default=list)
    grants = models.JSONField(default=list)
    parties = models.JSONField(default=list)
    received = models.DateField(null=True, blank=True)
    billing = models.CharField(max_length=40, blank=True)
    notes = models.JSONField(default=list)
    created_at = models.DateField(auto_now_add=True)
    mortgage = models.JSONField(null=True, blank=True)
    approval = models.JSONField(default=dict)
    conflict = models.JSONField(default=dict)
    expected = models.CharField(max_length=20, blank=True)
    # [{name, role}]: judges / magistrates handling the case; decision = {outcome, text, date, court} once the court has decided
    judges = models.JSONField(default=list)
    decision = models.JSONField(default=dict)

    class Meta:
        ordering = ['-created_at', '-ref']


class CourtOrder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey(Matter, on_delete=models.CASCADE, related_name='orders')
    date = models.DateField()
    title = models.CharField(max_length=250)
    details = models.TextField(blank=True)
    issued_by = models.CharField(max_length=120, blank=True)
    due = models.DateField(null=True, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']


class Proceeding(models.Model):
    """One entry in the running record of what has happened in the case (filing, mention, hearing, ruling...)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey(Matter, on_delete=models.CASCADE, related_name='proceedings')
    date = models.DateField()
    stage = models.CharField(max_length=80)
    summary = models.TextField()
    next_step = models.CharField(max_length=300, blank=True)
    next_date = models.DateField(null=True, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']
