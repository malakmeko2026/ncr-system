# Generated manually - migrate engineer FK from User to Engineer

import django.db.models.deletion
from django.db import migrations, models


def migrate_engineers(apps, schema_editor):
    Engineer = apps.get_model('ncr', 'Engineer')
    NCR = apps.get_model('ncr', 'NCR')
    User = apps.get_model('accounts', 'User')

    assigned_ids = set(NCR.objects.filter(engineer__isnull=False).values_list('engineer_id', flat=True))
    user_map = {}

    for uid in assigned_ids:
        try:
            user = User.objects.get(pk=uid)
            eng = Engineer.objects.create(
                name=user.get_full_name() or user.username,
                is_active=user.is_active
            )
            user_map[uid] = eng.pk
        except User.DoesNotExist:
            pass

    for ncr in NCR.objects.filter(engineer__isnull=False):
        eng_id = user_map.get(ncr.engineer_id)
        if eng_id:
            ncr.engineer_info_id = eng_id
            ncr.save(update_fields=['engineer_info'])


class Migration(migrations.Migration):

    dependencies = [
        ('ncr', '0005_engineer_model'),
    ]

    operations = [
        migrations.RunPython(migrate_engineers),
        migrations.RemoveField(
            model_name='ncr',
            name='engineer',
        ),
        migrations.RenameField(
            model_name='ncr',
            old_name='engineer_info',
            new_name='engineer',
        ),
    ]
