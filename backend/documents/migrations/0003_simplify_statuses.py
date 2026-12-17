from django.db import migrations

MAP = {'Advocate Review': 'In Review', 'Senior Review': 'In Review', 'Partner Approval': 'In Review', 'Final': 'Approved'}


def forwards(apps, schema_editor):
    Document = apps.get_model('documents', 'Document')
    for old, new in MAP.items():
        Document.objects.filter(status=old).update(status=new)


class Migration(migrations.Migration):
    dependencies = [('documents', '0002_document_client_document_created_by_and_more')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
