from django.core.management.base import BaseCommand
from apps.workflow.models import DashboardPermission
from apps.accounts.models import Role


class Command(BaseCommand):
    help = 'Initialize DashboardPermission: all roles can view all widgets'

    def handle(self, *args, **options):
        DashboardPermission.objects.all().delete()
        widgets = [w[0] for w in DashboardPermission.WIDGET_CHOICES]
        created = 0
        for role in Role.objects.all():
            for widget in widgets:
                DashboardPermission.objects.create(role=role, widget=widget, can_view=True)
                created += 1
        self.stdout.write(self.style.SUCCESS(f'Created {created} DashboardPermission record(s)'))
