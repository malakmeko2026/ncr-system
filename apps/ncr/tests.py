import os, io
from datetime import date, datetime, timedelta
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone
from django.conf import settings

User = get_user_model()

# ============================== MODEL TESTS ==============================

class EngineerModelTest(TestCase):
    def setUp(self):
        from apps.ncr.models import Engineer
        self.engineer = Engineer.objects.create(name='مهندس اختبار', phone='0123456789')

    def test_engineer_creation(self):
        from apps.ncr.models import Engineer
        self.assertEqual(Engineer.objects.count(), 1)
        self.assertEqual(str(self.engineer), 'مهندس اختبار')
        self.assertTrue(self.engineer.is_active)

    def test_engineer_ordering(self):
        from apps.ncr.models import Engineer
        Engineer.objects.create(name='أحمد')
        Engineer.objects.create(name='باسم')
        names = list(Engineer.objects.values_list('name', flat=True))
        self.assertEqual(names, sorted(names))


class NCRModelTest(TestCase):
    def setUp(self):
        from apps.ncr.models import Engineer, NCR
        from apps.workflow.models import WorkflowStage
        from apps.ncr.models import NCRStage
        self.user = User.objects.create_user(username='ncruser', password='pass123')
        self.engineer = Engineer.objects.create(name='مهندس')
        self.ncr = NCR.objects.create(
            ncr_number='TEST001', old_number='CNT001',
            project_name='مشروع اختبار', description='وصف',
            engineer=self.engineer, created_by=self.user,
            discovery_date=date.today()
        )
        ws1 = WorkflowStage.objects.create(name='Quality', name_ar='الجودة', order=1, planned_days=2)
        ws2 = WorkflowStage.objects.create(name='Warehouse', name_ar='المخزن', order=2, planned_days=3)
        NCRStage.objects.create(ncr=self.ncr, stage=ws1)
        NCRStage.objects.create(ncr=self.ncr, stage=ws2)

    def test_ncr_creation(self):
        from apps.ncr.models import NCR
        self.assertEqual(NCR.objects.count(), 1)
        self.assertEqual(str(self.ncr), 'TEST001')
        self.assertEqual(self.ncr.engineer.name, 'مهندس')

    def test_ncr_default_status(self):
        self.assertEqual(self.ncr.status, 'OPEN')

    def test_status_update_closed(self):
        for s in self.ncr.stages.all():
            s.is_completed = True
            s.start_date = timezone.now() - timedelta(days=1)
            s.end_date = timezone.now()
            s.save()
        self.ncr.refresh_from_db()
        self.assertEqual(self.ncr.status, 'CLOSED')
        self.assertIsNotNone(self.ncr.closed_at)

    def test_get_current_stage_name(self):
        name = self.ncr.get_current_stage_name()
        self.assertIn(name, ['Quality', 'الجودة'])

    def test_engineer_delete_keeps_ncr(self):
        from apps.ncr.models import Engineer
        eng = self.ncr.engineer
        eng.delete()
        self.ncr.refresh_from_db()
        self.assertIsNone(self.ncr.engineer)


class NCRStageModelTest(TestCase):
    def setUp(self):
        from apps.ncr.models import Engineer, NCR, NCRStage
        from apps.workflow.models import WorkflowStage
        self.user = User.objects.create_user(username='stageuser', password='pass123')
        self.engineer = Engineer.objects.create(name='مهندس المرحلة')
        self.ncr = NCR.objects.create(
            ncr_number='STAGE001', project_name='اختبار المراحل',
            description='وصف', engineer=self.engineer,
            created_by=self.user, discovery_date=date.today()
        )
        self.ws = WorkflowStage.objects.create(name='Test', name_ar='اختبار', order=1, planned_days=3)
        self.stage = NCRStage.objects.create(ncr=self.ncr, stage=self.ws)

    def test_stage_performance_on_complete(self):
        self.stage.is_completed = True
        self.stage.start_date = timezone.now() - timedelta(days=2)
        self.stage.end_date = timezone.now()
        self.stage.save()
        self.stage.refresh_from_db()
        self.assertEqual(self.stage.actual_days, 2)
        self.assertGreater(self.stage.efficiency, 0)


class AuditLogModelTest(TestCase):
    def setUp(self):
        from apps.ncr.models import Engineer, NCR, AuditLog
        self.user = User.objects.create_user(username='audituser', password='pass123')
        self.engineer = Engineer.objects.create(name='مهندس تدقيق')
        self.ncr = NCR.objects.create(
            ncr_number='AUDIT001', project_name='اختبار التدقيق',
            description='وصف', engineer=self.engineer,
            created_by=self.user, discovery_date=date.today()
        )
        self.log = AuditLog.objects.create(user=self.user, ncr=self.ncr, action='CREATE', description='تم الإنشاء')

    def test_audit_log_creation(self):
        self.assertEqual(self.log.action, 'CREATE')

    def test_audit_log_ordering(self):
        from apps.ncr.models import AuditLog
        AuditLog.objects.create(user=self.user, ncr=self.ncr, action='UPDATE', description='تحديث')
        self.assertEqual(AuditLog.objects.count(), 2)
        self.assertEqual(AuditLog.objects.first().action, 'UPDATE')

    def test_audit_log_ncr_nullable(self):
        from apps.ncr.models import AuditLog
        log = AuditLog.objects.create(user=self.user, action='COMMENT', description='بدون NCR')
        self.assertIsNone(log.ncr)


# ============================== VIEW TESTS ==============================

class NCRViewTest(TestCase):
    def setUp(self):
        from apps.ncr.models import Engineer, NCR
        from apps.workflow.models import WorkflowStage
        self.client = Client()
        self.user = User.objects.create_user(username='testadmin', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr', 'change_ncr'])
        self.user.user_permissions.add(*perms)
        self.engineer = Engineer.objects.create(name='مهندس عرض')
        WorkflowStage.objects.create(name='Quality', name_ar='الجودة', order=1, planned_days=2, is_active=True)
        self.client.login(username='testadmin', password='pass123')

    def test_ncr_list_authenticated(self):
        r = self.client.get(reverse('ncr:list'))
        self.assertEqual(r.status_code, 200)

    def test_ncr_create_get(self):
        r = self.client.get(reverse('ncr:create'))
        self.assertEqual(r.status_code, 200)

    def test_ncr_create_post_valid(self):
        r = self.client.post(reverse('ncr:create'), {
            'ncr_number': 'VIEW001', 'project_name': 'اختبار العرض',
            'description': 'وصف', 'engineer': self.engineer.pk,
            'discovery_date': date.today().isoformat()
        })
        self.assertEqual(r.status_code, 302)

    def test_ncr_create_post_invalid(self):
        r = self.client.post(reverse('ncr:create'), {'ncr_number': '', 'project_name': '', 'description': ''})
        self.assertEqual(r.status_code, 200)

    def test_ncr_detail(self):
        from apps.ncr.models import NCR
        ncr = NCR.objects.create(
            ncr_number='DETAIL001', project_name='اختبار التفاصيل',
            description='وصف', engineer=self.engineer,
            created_by=self.user, discovery_date=date.today()
        )
        r = self.client.get(reverse('ncr:detail', args=[ncr.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'DETAIL001')

    def test_ncr_detail_404(self):
        r = self.client.get(reverse('ncr:detail', args=[99999]))
        self.assertEqual(r.status_code, 404)

    def test_ncr_update(self):
        from apps.ncr.models import NCR
        ncr = NCR.objects.create(
            ncr_number='EDIT001', project_name='اختبار التعديل',
            description='قديم', engineer=self.engineer,
            created_by=self.user, discovery_date=date.today()
        )
        r = self.client.post(reverse('ncr:update', args=[ncr.pk]), {
            'ncr_number': 'EDIT001', 'project_name': 'اختبار التعديل',
            'description': 'جديد', 'engineer': self.engineer.pk,
            'discovery_date': date.today().isoformat()
        })
        self.assertEqual(r.status_code, 302)
        ncr.refresh_from_db()
        self.assertEqual(ncr.description, 'جديد')


class DuplicateCheckTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='dupuser', password='pass123')
        from apps.ncr.models import Engineer, NCR
        self.engineer = Engineer.objects.create(name='مهندس مكرر')
        NCR.objects.create(
            ncr_number='DUP001', old_number='DUP-CNT', project_name='مشروع مكرر',
            description='وصف', engineer=self.engineer, created_by=self.user,
            discovery_date=date.today()
        )
        self.client.login(username='dupuser', password='pass123')

    def test_duplicate_old_number(self):
        r = self.client.get(reverse('ncr:check_duplicate'), {'old_number': 'DUP-CNT'})
        self.assertTrue(r.json()['exists'])

    def test_duplicate_project_name(self):
        r = self.client.get(reverse('ncr:check_duplicate'), {'project_name': 'مشروع مكرر'})
        self.assertTrue(r.json()['exists'])

    def test_duplicate_ncr_number(self):
        r = self.client.get(reverse('ncr:check_duplicate'), {'ncr_number': 'DUP001'})
        self.assertTrue(r.json()['exists'])

    def test_no_duplicate(self):
        r = self.client.get(reverse('ncr:check_duplicate'), {'old_number': 'NONEXISTENT'})
        self.assertFalse(r.json()['exists'])

    def test_exclude_current(self):
        from apps.ncr.models import NCR
        ncr = NCR.objects.get(ncr_number='DUP001')
        r = self.client.get(reverse('ncr:check_duplicate'), {'old_number': 'DUP-CNT', 'exclude': ncr.pk})
        self.assertFalse(r.json()['exists'])  # only one NCR with that number, excluded

    def test_empty_params(self):
        r = self.client.get(reverse('ncr:check_duplicate'))
        self.assertFalse(r.json()['exists'])


class ExportImportTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='expuser', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr'])
        self.user.user_permissions.add(*perms)
        from apps.ncr.models import Engineer, NCR
        from apps.workflow.models import WorkflowStage
        Engineer.objects.create(name='مهندس تصدير')
        WorkflowStage.objects.create(name='Quality', name_ar='الجودة', order=1, planned_days=2, is_active=True)
        NCR.objects.create(
            ncr_number='EXP001', project_name='اختبار التصدير',
            description='وصف', engineer=None, created_by=self.user,
            discovery_date=date.today()
        )
        self.client.login(username='expuser', password='pass123')

    def test_export_excel(self):
        r = self.client.get(reverse('ncr:export_excel'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('spreadsheetml', r['Content-Type'])

    def test_export_with_filters(self):
        r = self.client.get(reverse('ncr:export_excel'), {'status': 'OPEN'})
        self.assertEqual(r.status_code, 200)

    def test_import_excel_no_file(self):
        r = self.client.post(reverse('ncr:import_excel'))
        self.assertEqual(r.status_code, 302)


# ============================== SECURITY TESTS ==============================

class SecurityTest(TestCase):
    def test_login_page_public(self):
        r = self.client.get(reverse('accounts:login'))
        self.assertEqual(r.status_code, 200)

    def test_protected_views_redirect(self):
        for name in ['dashboard:home', 'ncr:list', 'ncr:create', 'accounts:profile', 'reports:list', 'settings:dashboard']:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, f'{name} should redirect')

    def test_csrf_token_present_on_login(self):
        r = self.client.get(reverse('accounts:login'))
        self.assertContains(r, 'csrfmiddlewaretoken')

    def test_settings_staff_only(self):
        self.client.login(username='regular', password='pass123')
        User.objects.create_user(username='regular', password='pass123', is_staff=False)
        r = self.client.get(reverse('settings:dashboard'))
        self.assertEqual(r.status_code, 302)


# ============================== LOCALE TESTS ==============================

class LocaleTest(TestCase):
    def test_po_file_exists(self):
        po = settings.BASE_DIR / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.po'
        self.assertTrue(po.exists())

    def test_mo_file_exists(self):
        mo = settings.BASE_DIR / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.mo'
        self.assertTrue(mo.exists())

    def test_po_all_translated(self):
        try:
            import polib
        except ImportError:
            self.skipTest('polib not installed')
        po = polib.pofile(str(settings.BASE_DIR / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.po'))
        untranslated = [e for e in po if not e.translated and not e.obsolete]
        self.assertEqual(len(untranslated), 0, f'{len(untranslated)} untranslated')


# ============================== INTEGRATION TESTS ==============================

class FullWorkflowIntegrationTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='fulltest', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr', 'change_ncr'])
        self.user.user_permissions.add(*perms)
        from apps.ncr.models import Engineer
        from apps.workflow.models import WorkflowStage
        Engineer.objects.create(name='مهندس تكامل')
        WorkflowStage.objects.create(name='Quality', name_ar='الجودة', order=1, planned_days=3, is_active=True)
        self.client.login(username='fulltest', password='pass123')

    def test_create_and_close_ncr(self):
        r = self.client.post(reverse('ncr:create'), {
            'ncr_number': 'FULL001', 'project_name': 'اختبار متكامل',
            'description': 'وصف', 'discovery_date': date.today().isoformat()
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        from apps.ncr.models import NCR
        ncr = NCR.objects.get(ncr_number='FULL001')
        self.assertEqual(ncr.status, 'OPEN')
        for stage in ncr.stages.all():
            stage.is_completed = True
            stage.start_date = timezone.now() - timedelta(days=1)
            stage.end_date = timezone.now()
            stage.save()
        ncr.refresh_from_db()
        self.assertEqual(ncr.status, 'CLOSED')
        self.assertIsNotNone(ncr.closed_at)

    def test_complete_stage_via_view(self):
        from apps.ncr.models import NCR, Engineer
        from apps.workflow.models import WorkflowStage
        eng = Engineer.objects.create(name='مهندس اختبار')
        ws = WorkflowStage.objects.create(name='Test', name_ar='اختبار', order=50, planned_days=3, is_active=True)
        ncr = NCR.objects.create(
            ncr_number='VIEW-COMPLETE', project_name='اختبار اكمال', description='وصف',
            engineer=eng, created_by=self.user, discovery_date=date.today()
        )
        from apps.ncr.models import NCRStage
        stage = NCRStage.objects.create(ncr=ncr, stage=ws)
        r = self.client.post(reverse('ncr:complete_stage', args=[ncr.pk, stage.pk]), {
            'start_date': '2026-06-10T09:00',
            'end_date': '2026-06-13T17:00',
            'remarks': 'تم',
            'is_completed': 'on',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        stage.refresh_from_db()
        self.assertTrue(stage.is_completed)
        self.assertIsNotNone(stage.assigned_to)

    def test_complete_stage_permission_denied(self):
        from apps.ncr.models import NCR, Engineer, NCRStage
        from apps.workflow.models import WorkflowStage
        eng = Engineer.objects.create(name='مهندس')
        ws = WorkflowStage.objects.create(name='Test2', name_ar='اختبار2', order=51, planned_days=3, is_active=True)
        ncr = NCR.objects.create(
            ncr_number='PERM-DENIED', project_name='اختبار المنع', description='وصف',
            engineer=eng, created_by=self.user, discovery_date=date.today()
        )
        stage = NCRStage.objects.create(ncr=ncr, stage=ws)
        regular_user = User.objects.create_user(username='regular_user', password='pass123')
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr'])
        regular_user.user_permissions.add(*perms)
        self.client.login(username='regular_user', password='pass123')
        r = self.client.post(reverse('ncr:complete_stage', args=[ncr.pk, stage.pk]), {
            'start_date': '2026-06-10T09:00',
            'end_date': '2026-06-13T17:00',
            'is_completed': 'on',
        }, follow=True)
        stage.refresh_from_db()
        self.assertFalse(stage.is_completed)

    def test_settings_engineer_crud(self):
        from apps.ncr.models import Engineer
        r = self.client.post(reverse('settings:engineer_create'), {'name': 'مهندس جديد', 'phone': '0111111111'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Engineer.objects.filter(name='مهندس جديد').exists())
        eng = Engineer.objects.get(name='مهندس جديد')
        r = self.client.post(reverse('settings:engineer_update', args=[eng.pk]), {'name': 'مهندس محدث', 'phone': '0222222222'})
        eng.refresh_from_db()
        self.assertEqual(eng.name, 'مهندس محدث')
        r = self.client.post(reverse('settings:engineer_delete', args=[eng.pk]))
        self.assertFalse(Engineer.objects.filter(pk=eng.pk).exists())
