from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class WorkflowStageModelTest(TestCase):
    def setUp(self):
        from apps.workflow.models import WorkflowStage
        self.stage = WorkflowStage.objects.create(
            name='Test Stage', name_ar='مرحلة اختبار', order=1, planned_days=3
        )

    def test_stage_creation(self):
        self.assertIn('Test Stage', str(self.stage))

    def test_display_name_arabic(self):
        from django.utils.translation import activate
        activate('ar')
        name = self.stage.display_name()
        self.assertEqual(name, 'مرحلة اختبار')
        activate('en')

    def test_display_name_english(self):
        from django.utils.translation import activate
        activate('en')
        name = self.stage.display_name()
        self.assertEqual(name, 'Test Stage')
        activate('en')

    def test_stage_ordering(self):
        from apps.workflow.models import WorkflowStage
        WorkflowStage.objects.create(name='A', name_ar='أ', order=5, planned_days=1)
        WorkflowStage.objects.create(name='B', name_ar='ب', order=3, planned_days=2)
        stages = WorkflowStage.objects.filter(is_active=True).order_by('order')
        self.assertEqual(stages[0].order, 1)  # from setUp
        self.assertEqual(stages[1].order, 3)  # B
        self.assertEqual(stages[2].order, 5)  # A
