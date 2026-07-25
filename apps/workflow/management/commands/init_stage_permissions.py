from django.core.management.base import BaseCommand
from apps.workflow.models import WorkflowStage, StagePermission


class Command(BaseCommand):
    help = 'Initialize StagePermission records for all stages based on assigned_roles'

    def handle(self, *args, **options):
        created = 0
        for stage in WorkflowStage.objects.filter(is_active=True):
            roles = [r.strip().upper() for r in stage.assigned_roles.split(',') if r.strip()]
            for role in roles:
                _, was_created = StagePermission.objects.get_or_create(
                    stage=stage, role=role,
                    defaults={'can_view': True, 'can_complete': True, 'can_assign': False}
                )
                if was_created:
                    created += 1
        self.stdout.write(self.style.SUCCESS(f'Created {created} StagePermission record(s)'))
