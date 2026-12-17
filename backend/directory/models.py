import uuid

from django.conf import settings
from django.db import models


class Lawyer(models.Model):
    """A lawyer or advocate of the firm, as shown on the public website. Managed only by the Super Admin.
    It can be linked to a staff account (`user`): that link gives the profile its direct contact details when none are typed
    in, and routes consultation requests made for this lawyer to that staff member."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    full_name = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=[('Advocate', 'Advocate'), ('Lawyer', 'Lawyer'), ('Associate', 'Associate'), ('Notary', 'Notary')], default='Advocate')
    position = models.CharField(max_length=120, blank=True)  # e.g. "Managing Partner", "Senior Associate"
    roll_no = models.CharField(max_length=40, blank=True)
    qualifications = models.TextField(blank=True)
    bio = models.TextField(blank=True)
    specialisations = models.JSONField(default=list)
    languages = models.JSONField(default=list)
    email = models.CharField(max_length=254, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(max_length=30, blank=True)
    show_contact = models.BooleanField(default=True)
    published = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=100)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    photo_stored = models.CharField(max_length=32, blank=True)  # random file name; never sent to browsers
    photo_type = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'full_name']
