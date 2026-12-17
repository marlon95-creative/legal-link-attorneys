from django.db import migrations, models


def to_staff(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.exclude(role='superadmin').update(role='staff')


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]
    operations = [
        migrations.RemoveConstraint(model_name='user', name='user_role_valid'),
        migrations.RunPython(to_staff, migrations.RunPython.noop),
        migrations.AlterField(model_name='user', name='role', field=models.CharField(choices=[('superadmin', 'superadmin'), ('staff', 'staff')], default='staff', max_length=20)),
        migrations.AddConstraint(model_name='user', constraint=models.CheckConstraint(condition=models.Q(role__in=('superadmin', 'staff')), name='user_role_valid')),
    ]
