import random
from datetime import timedelta, datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.ncr.models import NCR, NCRStage, AuditLog
from apps.workflow.models import WorkflowStage

User = get_user_model()

PROJECTS = ['Tower A', 'Tower B', 'Villa Complex', 'Factory Expansion', 'Bridge Construction',
            'Highway Project', 'Water Treatment Plant', 'Solar Farm', 'Hospital Wing',
            'School Building', 'Warehouse Extension', 'Shopping Mall', 'Residential Complex']

REMARKS = ['', 'Completed on time', 'Minor delay resolved', 'Rework done', 'Approved after inspection',
           'Material replaced', 'Welding rework completed', 'Paint touch-up done']


class Command(BaseCommand):
    help = 'Seed 500 random NCRs for testing'

    def handle(self, *args, **options):
        admin = User.objects.filter(is_superuser=True).first()
        if not admin:
            admin = User.objects.create_user(
                username='admin', password='admin123change',
                is_staff=True, is_superuser=True
            )
            self.stdout.write(self.style.WARNING('Admin user created with default password "admin123change" - change immediately'))

        engineers = list(User.objects.all())
        stages = list(WorkflowStage.objects.filter(is_active=True).order_by('order'))
        existing = set(NCR.objects.values_list('ncr_number', flat=True))
        count = 0

        self.stdout.write('Seeding 500 NCRs...')

        while count < 500:
            ncr_num = f'NCR-{random.randint(10000, 99999)}'
            if ncr_num in existing:
                continue
            existing.add(ncr_num)

            project = random.choice(PROJECTS)
            discovery_date = timezone.now() - timedelta(days=random.randint(1, 90))
            engineer = random.choice(engineers) if engineers else None

            ncr = NCR(
                ncr_number=ncr_num,
                old_number=str(random.randint(100, 9999)) if random.random() > 0.4 else '',
                project_name=project,
                description=f'Non-conformance in {project} - corrective action required.',
                engineer=engineer,
                discovery_date=discovery_date.date(),
                created_by=admin,
            )
            ncr.save()
            NCR.objects.filter(pk=ncr.pk).update(created_at=discovery_date - timedelta(days=random.randint(0, 3)))

            completed_stages = 0
            for i, stage in enumerate(stages):
                cumulative_planned = sum(s.planned_days for s in stages[:i + 1])
                ncr_stage = NCRStage(ncr=ncr, stage=stage)

                if i == 0 and random.random() < 0.35:
                    ncr_stage.is_completed = False
                    ncr_stage.performance = 'PENDING'
                elif i == completed_stages and random.random() < 0.55:
                    ncr_stage.is_completed = True
                    start_day = sum(s.planned_days for s in stages[:i]) + 1 if i > 0 else 1
                    end_offset = cumulative_planned + random.randint(-2, 5)
                    end_dt = discovery_date + timedelta(days=max(1, end_offset))
                    ncr_stage.start_date = discovery_date + timedelta(days=start_day)
                    ncr_stage.end_date = end_dt
                    ncr_stage.actual_days = max(1, (end_dt - ncr_stage.start_date).days)
                    cumulative_actual = max(1, (end_dt - discovery_date).days)
                    if cumulative_actual < cumulative_planned:
                        ncr_stage.performance = 'EXCELLENT'
                        ncr_stage.saved_days = cumulative_planned - cumulative_actual
                        ncr_stage.efficiency = round((cumulative_planned / cumulative_actual) * 100, 2)
                    elif cumulative_actual == cumulative_planned:
                        ncr_stage.performance = 'GOOD'
                        ncr_stage.efficiency = 100
                    else:
                        ncr_stage.performance = 'DELAYED'
                        ncr_stage.delay_days = cumulative_actual - cumulative_planned
                        ncr_stage.efficiency = round((cumulative_planned / cumulative_actual) * 100, 2)
                    completed_stages += 1
                else:
                    ncr_stage.is_completed = False
                    ncr_stage.performance = 'PENDING'

                ncr_stage.remarks = random.choice(REMARKS)
                ncr_stage.save()

            AuditLog.objects.create(
                user=admin, ncr=ncr, action='CREATE',
                description=f'NCR {ncr.ncr_number} created (seed)'
            )

            count += 1
            if count % 100 == 0:
                self.stdout.write(f'  {count} NCRs created...')

        self.stdout.write(self.style.SUCCESS(f'Successfully seeded {count} NCRs'))
