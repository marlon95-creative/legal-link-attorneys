from .models import Setting

DEFAULTS = {'reminders': [7, 3, 1, 0], 'requireApprovalBeforeProgress': False, 'maxFileMB': 5,
            'allowedTypes': ['pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'txt']}


def get_settings():
    s = dict(DEFAULTS)
    row = Setting.objects.filter(key='workflow').first()
    if row:
        s.update(row.value)
    return s


def save_settings(values):
    Setting.objects.update_or_create(key='workflow', defaults={'value': values})
