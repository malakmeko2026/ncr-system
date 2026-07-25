from django.core.management.base import BaseCommand
from apps.workflow.models import WorkflowStage, StagePermission
from apps.accounts.models import User


class Command(BaseCommand):
    help = 'Reset stage permissions: each role can only view/complete their own stage'

    def handle(self, *args, **options):
        StagePermission.objects.all().delete()
        created = 0
        role_map = {
            'QUALITY': 'QUALITY',
            'TECHNICAL': 'TECHNICAL',
            'WAREHOUSE': 'WAREHOUSE',
            'PAINTING': 'PAINTING',
            'FACTORY': 'FACTORY',
            'INSTALLATION': 'INSTALLATION',
            'MANAGER': 'MANAGER',
        }
        for stage in WorkflowStage.objects.filter(is_active=True).order_by('order'):
            roles = [r.strip().upper() for r in stage.assigned_roles.split(',') if r.strip()]
            for role in roles:
                StagePermission.objects.create(
                    stage=stage, role=role,
                    can_view=True,
                    can_complete=True,
                    can_assign=False,
                )
                created += 1
            # MANAGER and ADMIN can view all stages but not complete
            for extra_role in ['MANAGER', 'ADMIN']:
                if extra_role not in roles:
                    StagePermission.objects.create(
                        stage=stage, role=extra_role,
                        can_view=True,
                        can_complete=False,
                        can_assign=False,
                    )
                    created += 1
        self.stdout.write(self.style.SUCCESS(f'Reset {created} StagePermission record(s)'))
        self.stdout.write('Each role can now only see their assigned stage.')
        self.stdout.write('MANAGER and ADMIN can view all stages.')
