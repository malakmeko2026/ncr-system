from django.core.management.base import BaseCommand
from apps.workflow.models import ModulePermission
from apps.accounts.models import Role


class Command(BaseCommand):
    help = 'Initialize ModulePermission records: all roles can access all modules'

    def handle(self, *args, **options):
        ModulePermission.objects.all().delete()
        modules = ['DASHBOARD', 'NCR_LIST', 'REPORTS']
        created = 0
        for role in Role.objects.all():
            for module in modules:
                ModulePermission.objects.create(
                    role=role,
                    module=module,
                    can_access=True
                )
                created += 1
        self.stdout.write(self.style.SUCCESS(f'Created {created} ModulePermission record(s)'))
        self.stdout.write('All roles can now access all modules by default.')
