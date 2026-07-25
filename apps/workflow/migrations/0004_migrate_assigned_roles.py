from django.db import migrations


def migrate_assigned_roles(apps, schema_editor):
    WorkflowStage = apps.get_model('workflow', 'WorkflowStage')
    StagePermission = apps.get_model('workflow', 'StagePermission')
    for stage in WorkflowStage.objects.iterator():
        if not stage.assigned_roles:
            continue
        roles = [r.strip() for r in stage.assigned_roles.split(',') if r.strip()]
        for role in roles:
            StagePermission.objects.get_or_create(
                stage=stage, role=role,
                defaults={'can_view': True, 'can_complete': True}
            )


class Migration(migrations.Migration):

    dependencies = [
        ('workflow', '0003_stagepermission'),
    ]

    operations = [
        migrations.RunPython(migrate_assigned_roles, migrations.RunPython.noop),
    ]
