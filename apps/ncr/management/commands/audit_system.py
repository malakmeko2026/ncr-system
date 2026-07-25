from django.core.management.base import BaseCommand
from django.utils.translation import gettext as _
from apps.ncr.models import NCR, NCRStage, AuditLog
from apps.workflow.models import WorkflowStage
from apps.accounts.models import User
from django.db.models import Q
import re


class Command(BaseCommand):
    help = 'Scan the system for data inconsistencies, configuration errors, and potential issues'

    def handle(self, *args, **options):
        issues = []
        warnings = []

        # --- 1. Workflow Stage Issues ---
        stages = WorkflowStage.objects.filter(is_active=True).order_by('order')
        if not stages.exists():
            issues.append('ERROR: No active workflow stages configured')
        else:
            orders = list(stages.values_list('order', flat=True))
            expected = list(range(1, len(stages) + 1))
            if orders != expected:
                issues.append(f'WARNING: Stage ordering gap - current orders: {orders}, expected: {expected}')
            for s in stages:
                if not s.name_ar:
                    issues.append(f'ERROR: Stage "{s.name}" has no Arabic name')
                if s.planned_days < 1:
                    issues.append(f'ERROR: Stage "{s.name}" has planned_days={s.planned_days}')

        # --- 2. NCR Data Consistency ---
        total = NCR.objects.count()
        self.stdout.write(f'Total NCRs: {total}')
        for ncr in NCR.objects.select_related('engineer').all():
            stage_count = ncr.stages.count()
            if stage_count == 0:
                issues.append(f'ERROR: NCR {ncr.ncr_number} (ID={ncr.pk}) has no stages')
                continue
            if stage_count != stages.count():
                issues.append(f'WARNING: NCR {ncr.ncr_number} has {stage_count} stages, expected {stages.count()}')
            completed = ncr.stages.filter(is_completed=True).count()
            if completed == stage_count and ncr.status != 'CLOSED':
                issues.append(f'ERROR: NCR {ncr.ncr_number} all stages completed but status={ncr.status}')
            if completed > 0 and completed < stage_count and ncr.status == 'OPEN':
                issues.append(f'WARNING: NCR {ncr.ncr_number} has {completed}/{stage_count} stages done but status=OPEN')
            if completed == 0 and ncr.status == 'CLOSED':
                issues.append(f'ERROR: NCR {ncr.ncr_number} status=CLOSED but no stages completed')
            if ncr.priority == 'CRITICAL' and ncr.status == 'CLOSED':
                warnings.append(f'NCR {ncr.ncr_number} is CRITICAL priority but CLOSED')
            if not ncr.project_name:
                issues.append(f'ERROR: NCR {ncr.ncr_number} has no project_name')
            if not ncr.description:
                issues.append(f'WARNING: NCR {ncr.ncr_number} has empty description')
            if ncr.discovery_date and ncr.discovery_date.year < 2020:
                issues.append(f'WARNING: NCR {ncr.ncr_number} discovery_date={ncr.discovery_date} seems too old')

            # Check stage dates consistency
            for st in ncr.stages.filter(is_completed=True):
                if st.start_date and st.end_date and st.start_date > st.end_date:
                    issues.append(f'ERROR: NCR {ncr.ncr_number} stage "{st.stage.name}" start_date > end_date')
                if st.actual_days == 0 and st.is_completed:
                    issues.append(f'WARNING: NCR {ncr.ncr_number} stage "{st.stage.name}" completed with actual_days=0')
                if st.delay_days > 365:
                    issues.append(f'WARNING: NCR {ncr.ncr_number} stage "{st.stage.name}" delay_days={st.delay_days} > 365')

        # --- 3. User Issues ---
        for u in User.objects.all():
            if not u.is_active and u.assigned_ncrs.filter(status='IN_PROGRESS').exists():
                issues.append(f'WARNING: Inactive user "{u.username}" has in-progress NCRs')
            if not u.email:
                warnings.append(f'User "{u.username}" has no email')

        # --- 4. Translation Issues ---
        import subprocess, sys, os
        from pathlib import Path
        base = Path(__file__).resolve().parent.parent.parent.parent.parent
        po_path = base / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.po'
        if po_path.exists():
            content = po_path.read_text(encoding='utf-8')
            msgids = re.findall(r'^msgid "(.+)"', content, re.MULTILINE)
            msgstrs = re.findall(r'^msgstr "(.+)"', content, re.MULTILINE)
            empty = sum(1 for s in msgstrs if s == '')
            if empty > 0:
                issues.append(f'WARNING: {empty} translation(s) have empty msgstr')

            # Check for duplicate msgid
            from collections import Counter
            dupes = [k for k, v in Counter(msgids).items() if v > 1]
            if dupes:
                issues.append(f'WARNING: Duplicate msgid entries in .po: {", ".join(dupes[:10])}')
        else:
            issues.append('ERROR: Arabic .po file not found at %s' % po_path)

        # --- 5. System Configuration ---
        from django.conf import settings
        if settings.DEBUG:
            warnings.append('DEBUG=True in production - disable for deployment')
        if settings.SECRET_KEY == 'django-insecure-change-me-in-production':
            issues.append('ERROR: Using default insecure SECRET_KEY')

        # --- 6. Audit Log Issues ---
        orphaned = AuditLog.objects.filter(Q(ncr__isnull=True) & ~Q(action='COMMENT')).count()
        if orphaned > 0:
            issues.append(f'WARNING: {orphaned} audit log entries reference deleted NCRs')

        # --- 7. NCR Number Format ---
        for ncr in NCR.objects.all():
            if ncr.ncr_number and len(ncr.ncr_number) > 50:
                issues.append(f'ERROR: NCR {ncr.ncr_number} ncr_number too long ({len(ncr.ncr_number)} chars)')

        # --- Print Report ---
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(self.style.MIGRATE_HEADING('SYSTEM AUDIT REPORT'))
        self.stdout.write('=' * 60)

        if not issues and not warnings:
            self.stdout.write(self.style.SUCCESS('\nNo issues found. System is clean!'))
            return

        if issues:
            self.stdout.write(self.style.NOTICE(f'\n--- {len(issues)} ISSUE(S) ---'))
            for i, issue in enumerate(issues, 1):
                if issue.startswith('ERROR'):
                    self.stdout.write(self.style.ERROR(f'  {i}. {issue}'))
                else:
                    self.stdout.write(self.style.WARNING(f'  {i}. {issue}'))

        if warnings:
            self.stdout.write(self.style.NOTICE(f'\n--- {len(warnings)} WARNING(S) ---'))
            for i, w in enumerate(warnings, 1):
                self.stdout.write(self.style.WARNING(f'  {i}. {w}'))

        self.stdout.write('\n' + '=' * 60)
        summary = f'Scanned: {total} NCRs, {User.objects.count()} users, {stages.count()} stages'
        self.stdout.write(self.style.MIGRATE_HEADING(summary))
