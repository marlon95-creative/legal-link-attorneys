import uuid

from django.conf import settings
from django.db import models


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # A document belongs to a case, or to a client directly (letters, opinions, corporate papers), or both.
    matter = models.ForeignKey('matters.Matter', null=True, blank=True, on_delete=models.CASCADE, related_name='documents')
    client = models.ForeignKey('crm.Client', null=True, blank=True, on_delete=models.CASCADE, related_name='documents')
    person = models.CharField(max_length=120, blank=True)  # a person known through a corporate client (director, secretary...)
    generated = models.BooleanField(default=False)
    template = models.CharField(max_length=40, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    folder = models.CharField(max_length=80, blank=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=20, default='Draft')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateField(auto_now=True)
    # [{v, filename, size, type, by, at, note, stored}] ; `stored` (the random file name on disk) is never sent to clients
    versions = models.JSONField(default=list)

    class Meta:
        ordering = ['-updated_at']
        constraints = [models.CheckConstraint(condition=models.Q(matter__isnull=False) | models.Q(client__isnull=False), name='document_has_owner')]
