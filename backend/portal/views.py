import re

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from common.util import audit

from .models import AuditLog
from .settings_store import get_settings, save_settings


class SettingsSerializer(serializers.Serializer):
    reminders = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=365), max_length=10)
    requireApprovalBeforeProgress = serializers.BooleanField()
    maxFileMB = serializers.IntegerField(min_value=1, max_value=25)
    allowedTypes = serializers.ListField(child=serializers.CharField(max_length=6), min_length=1, max_length=15)

    def validate_allowedTypes(self, v):
        out = [x.strip().lower().lstrip('.') for x in v]
        if any(not re.fullmatch(r'[a-z0-9]{1,6}', x) for x in out):
            raise serializers.ValidationError('Use file extensions such as pdf, docx, png.')
        return out


class SettingsView(APIView):
    perms = {'get': None, 'put': 'settings.write'}

    def get(self, request):
        return Response(get_settings())

    def put(self, request):
        s = SettingsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        d['allowedTypes'] = sorted(set(x.lower() for x in d['allowedTypes']))
        # Executable or script types are never acceptable, whatever an administrator types.
        d['allowedTypes'] = [x for x in d['allowedTypes'] if x not in {'exe', 'bat', 'cmd', 'com', 'js', 'jar', 'sh', 'php', 'py', 'html', 'htm', 'svg', 'msi', 'dll', 'vbs', 'ps1'}]
        save_settings(d)
        audit(request, 'settings.update', 'settings', 'workflow', 'Workflow settings changed')
        return Response(get_settings())


class AuditView(APIView):
    perms = {'get': 'audit.read'}

    def get(self, request):
        try:
            limit = max(1, min(int(request.query_params.get('limit', 200)), 1000))
        except ValueError:
            limit = 200
        return Response([{'id': str(a.id), 'at': a.at.isoformat(), 'userId': str(a.user_id) if a.user_id else None, 'userName': a.user_name, 'action': a.action,
                          'entity': a.entity, 'entityId': a.entity_id, 'detail': a.detail} for a in AuditLog.objects.all()[:limit]])
