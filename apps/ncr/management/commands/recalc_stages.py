from django.core.management.base import BaseCommand
from apps.ncr.models import NCR, NCRStage
from services.calculations import calculate_stage_performance, calculate_ncr_summary


class Command(BaseCommand):
    help = 'Recalculate all existing NCRStage and NCR totals with per-stage logic'

    def handle(self, *args, **options):
        stages = NCRStage.objects.filter(is_completed=True)
        updated = 0
        for s in stages:
            if s.start_date and s.end_date:
                actual = (s.end_date - s.start_date).days or 1
                s.actual_days = actual
                result = calculate_stage_performance(s.stage.planned_days, actual)
                s.performance = result['performance']
                s.delay_days = result['delay_days']
                s.saved_days = result['saved_days']
                s.efficiency = result['efficiency']
                s.save(update_fields=['actual_days', 'performance', 'delay_days', 'saved_days', 'efficiency'])
                updated += 1
        self.stdout.write(self.style.SUCCESS(f'Recalculated {updated} completed stages'))

        recalc_ncrs = 0
        for ncr in NCR.objects.all():
            last_end = ncr.stages.filter(is_completed=True, end_date__isnull=False).order_by('-end_date').first()
            if last_end and ncr.status == 'CLOSED':
                ncr.closed_at = last_end.end_date
            ncr._calculate_total_delay_saved()
            ncr.update_priority_from_stages()
            ncr.update_status_from_stages()
            ncr.update_current_stage()
            ncr.save(update_fields=['priority', 'status', 'current_stage_order', 'closed_at', 'total_delay_days', 'total_saved_days'])
            recalc_ncrs += 1
        self.stdout.write(self.style.SUCCESS(f'Recalculated {recalc_ncrs} NCRs'))
