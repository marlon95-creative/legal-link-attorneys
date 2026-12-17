import uuid

from django.db import models


class Client(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=12, choices=[('Individual', 'Individual'), ('Corporate', 'Corporate')])
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    email = models.CharField(max_length=254, blank=True)
    address = models.CharField(max_length=300, blank=True)
    source = models.CharField(max_length=40, default='Other')
    notes = models.TextField(blank=True)
    id_details = models.CharField(max_length=200, blank=True)
    reg_no = models.CharField(max_length=80, blank=True)
    tin = models.CharField(max_length=40, blank=True)
    contacts = models.JSONField(default=list)
    created_at = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['name']


class Lead(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ref = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=200)
    email = models.CharField(max_length=254)
    phone = models.CharField(max_length=30, blank=True)
    service = models.CharField(max_length=120, default='General enquiry')
    lawyer = models.CharField(max_length=120, default='No preference')
    pref_date = models.CharField(max_length=10, blank=True)
    pref_time = models.CharField(max_length=5, blank=True)
    description = models.TextField()
    stage = models.CharField(max_length=30, default='Enquiry')
    source = models.CharField(max_length=40, default='Website')
    kind = models.CharField(max_length=20, default='Contact')
    matter_id = models.UUIDField(null=True, blank=True)
    # The staff member who owns this enquiry. Only the owner and the Super Admin can read the enquiry text.
    assigned_to = models.ForeignKey('accounts.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
