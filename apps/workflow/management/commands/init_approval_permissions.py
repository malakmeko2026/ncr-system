from django.core.management.base import BaseCommand
from apps.workflow.models import QualityApprovalPermission
from apps.accounts.models import Role


class Command(BaseCommand):
    help = 'Initialize QualityApprovalPermission: no role can approve by default'

    def handle(self, *args, **options):
        QualityApprovalPermission.objects.all().delete()
        approvals = [a[0] for a in QualityApprovalPermission.APPROVAL_CHOICES]
        created = 0
        for role in Role.objects.all():
            for approval in approvals:
                QualityApprovalPermission.objects.create(role=role, approval_type=approval, can_approve=False)
                created += 1
        self.stdout.write(self.style.SUCCESS(f'Created {created} QualityApprovalPermission record(s)'))
        self.stdout.write('All roles cannot approve by default. Enable in Settings > Approval Permissions.')
