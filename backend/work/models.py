import uuid

from django.conf import settings
from django.db import models

U = settings.AUTH_USER_MODEL


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=250)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='tasks')
    assignee = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    priority = models.CharField(max_length=10, default='Normal')
    due = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, default='Open')
    subtasks = models.JSONField(default=list)
    comments = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due', 'created_at']


class Event(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='events')
    kind = models.CharField(max_length=30, default='Hearing')
    court = models.CharField(max_length=200, blank=True)
    case_no = models.CharField(max_length=100, blank=True)
    judge = models.CharField(max_length=120, blank=True)
    date = models.DateField()
    time = models.CharField(max_length=5)
    advocate = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    clerk = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    location = models.CharField(max_length=200, blank=True)
    outcome = models.TextField(blank=True)
    next_date = models.CharField(max_length=10, blank=True)
    docs = models.CharField(max_length=500, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['date', 'time']


class Deadline(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='deadlines')
    title = models.CharField(max_length=250)
    due = models.DateField()
    owner = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    status = models.CharField(max_length=10, default='Open')
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['due']


class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    matter = models.ForeignKey('matters.Matter', on_delete=models.CASCADE, related_name='messages')
    author = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    body = models.TextField()
    at = models.DateTimeField(auto_now_add=True)
    internal = models.BooleanField(default=True)
    read_by = models.JSONField(default=list)

    class Meta:
        ordering = ['at']


class Notice(models.Model):
    """The firm feed. One table holds announcements to everyone, direct messages between two staff members, and the
    system lines that report what is happening in the firm (a new case, a hearing, a court order...)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=12, choices=[('announcement', 'announcement'), ('direct', 'direct'), ('system', 'system')])
    author = models.ForeignKey(U, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    author_name = models.CharField(max_length=120, blank=True)
    recipient = models.ForeignKey(U, null=True, blank=True, on_delete=models.CASCADE, related_name='+')
    matter = models.ForeignKey('matters.Matter', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_by = models.JSONField(default=list)

    class Meta:
        ordering = ['-created_at']


class PrivateNote(models.Model):
    """A staff member's own scratch pad. Nobody else can read it through the API, the Super Admin included."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(U, on_delete=models.CASCADE, related_name='+')
    title = models.CharField(max_length=120, blank=True)
    body = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
