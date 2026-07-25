from datetime import date, datetime
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.workflow.models import WorkflowStage
from django.db.models import Sum
from services.calculations import calculate_stage_performance


class Engineer(models.Model):
    name = models.CharField(max_length=100, verbose_name=_('Name'))
    phone = models.CharField(max_length=20, blank=True, verbose_name=_('Phone'))
    is_active = models.BooleanField(default=True, verbose_name=_('Active'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = _('Engineer')
        verbose_name_plural = _('Engineers')

    def __str__(self):
        return self.name


class NCR(models.Model):
    STATUS_CHOICES = [
        ('OPEN', _('Open')),
        ('IN_PROGRESS', _('In Progress')),
        ('CLOSED', _('Closed')),
    ]
    PRIORITY_CHOICES = [
        ('LOW', _('Low')),
        ('MEDIUM', _('Medium')),
        ('HIGH', _('High')),
        ('CRITICAL', _('Critical')),
    ]

    ncr_number = models.CharField(max_length=50, unique=True, verbose_name=_('NCR #'))
    old_number = models.CharField(max_length=50, blank=True, verbose_name=_('Contract #'))
    project_name = models.CharField(max_length=255, verbose_name=_('Project / Customer'))
    description = models.TextField(verbose_name=_('Description'))
    engineer = models.ForeignKey(
        'Engineer', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='assigned_ncrs', verbose_name=_('Responsible Engineer')
    )
    discovery_date = models.DateField(null=True, blank=True, verbose_name=_('Discovery Date'))

    priority = models.CharField(max_length=20, default='MEDIUM', db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    current_stage_order = models.IntegerField(default=0, help_text=_('Which stage the NCR is currently at'))
    total_delay_days = models.IntegerField(default=0, help_text=_('Total delay days from discovery to completion'))
    total_saved_days = models.IntegerField(default=0, help_text=_('Total saved days from discovery to completion'))

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='created_ncrs'
    )

    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def priority_display(self):
        try:
            level = PriorityLevel.objects.get(priority=self.priority)
            from django.utils.translation import get_language
            return level.name_ar if get_language() == 'ar' and level.name_ar else level.name
        except PriorityLevel.DoesNotExist:
            return self.get_priority_display()

    @property
    def priority_badge_class(self):
        level = PriorityLevel.objects.filter(priority=self.priority).first()
        return level.badge_class if level else 'bg-secondary'

    @property
    def priority_badge_color(self):
        level = PriorityLevel.objects.filter(priority=self.priority).first()
        if level:
            return level.chart_color
        return '#6C757D'

    @property
    def priority_badge_style(self):
        level = PriorityLevel.objects.filter(priority=self.priority).first()
        if level and level.color:
            return f'background-color: {level.color}; color: #fff'
        if level and 'text-dark' in level.badge_class:
            return ''
        if level:
            return f'background-color: {level.chart_color}'
        return ''

    def update_priority_from_stages(self):
        max_delay = self.stages.aggregate(models.Max('delay_days'))['delay_days__max'] or 0
        overall_delay = 0
        all_stages_list = list(self.stages.all())
        all_completed = all(s.is_completed for s in all_stages_list)
        if self.discovery_date:
            today = timezone.now().date()
            if all_completed:
                last_end = self.stages.filter(is_completed=True, end_date__isnull=False).order_by('-end_date').first()
                end_date = last_end.end_date if last_end else today
            else:
                end_date = today
            if isinstance(end_date, datetime):
                end_date = end_date.date()
            total_elapsed = max(1, (end_date - self.discovery_date).days)
            total_planned = self.stages.aggregate(total=Sum('stage__planned_days'))['total'] or 0
            if total_elapsed > total_planned:
                overall_delay = total_elapsed - total_planned
        max_overall = max(max_delay, overall_delay)
        self.priority = PriorityLevel.get_priority_for_delay(max_overall, all_completed)

    def update_status_from_stages(self):
        completed = self.stages.filter(is_completed=True).count()
        total = self.stages.count()
        if completed == total and total > 0:
            self.status = 'CLOSED'
            last_end = self.stages.filter(is_completed=True, end_date__isnull=False).order_by('-end_date').first()
            self.closed_at = last_end.end_date if last_end else timezone.now()
            self._calculate_total_delay_saved()
        elif completed > 0:
            self.status = 'IN_PROGRESS'
        else:
            self.status = 'OPEN'

    def _calculate_total_delay_saved(self):
        all_stages_list = list(self.stages.all())
        all_completed = all(s.is_completed for s in all_stages_list)
        if not all_completed or not self.discovery_date:
            return
        last_end = self.stages.filter(is_completed=True, end_date__isnull=False).order_by('-end_date').first()
        if not last_end:
            return
        end = last_end.end_date
        if isinstance(end, datetime) and isinstance(self.discovery_date, date):
            if timezone.is_naive(end):
                end = timezone.make_aware(end, timezone.get_current_timezone())
            discovery = timezone.make_aware(
                timezone.datetime.combine(self.discovery_date, timezone.datetime.min.time()),
                timezone.get_current_timezone()
            )
            total_actual = max(1, (end - discovery).days)
            total_planned = self.stages.aggregate(total=Sum('stage__planned_days'))['total'] or 0
            from services.calculations import calculate_ncr_summary
            result = calculate_ncr_summary(total_planned, total_actual)
            self.total_delay_days = result['delay_days']
            self.total_saved_days = result['saved_days']

    def update_current_stage(self):
        next_stage = self.stages.filter(is_completed=False).order_by('stage__order').first()
        if next_stage:
            self.current_stage_order = next_stage.stage.order
        else:
            self.current_stage_order = self.stages.count()

    def get_current_stage_name(self):
        try:
            stage = self.stages.select_related('stage').get(stage__order=self.current_stage_order)
            return stage.stage.display_name()
        except (NCRStage.DoesNotExist, NCRStage.MultipleObjectsReturned, AttributeError):
            return '-'

    def __str__(self):
        return self.ncr_number


class NCRStage(models.Model):
    PERFORMANCE_CHOICES = [
        ('PENDING', _('Pending')),
        ('IN_PROGRESS', _('In Progress')),
        ('EXCELLENT', _('Excellent')),
        ('GOOD', _('Good')),
        ('DELAYED', _('Delayed')),
    ]

    ncr = models.ForeignKey(NCR, on_delete=models.CASCADE, related_name='stages')
    stage = models.ForeignKey(WorkflowStage, on_delete=models.CASCADE)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='stage_tasks'
    )
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    actual_days = models.IntegerField(default=0)
    delay_days = models.IntegerField(default=0)
    saved_days = models.IntegerField(default=0)
    efficiency = models.FloatField(default=0.0)
    performance = models.CharField(max_length=20, choices=PERFORMANCE_CHOICES, default='PENDING', db_index=True)
    remarks = models.TextField(blank=True)
    is_completed = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ['stage__order']
        unique_together = ('ncr', 'stage')

    def save(self, *args, **kwargs):
        if self.is_completed:
            if not self.start_date:
                self.start_date = timezone.now()
            if not self.end_date:
                self.end_date = timezone.now()
            start = self.start_date
            end = self.end_date
            if timezone.is_naive(start):
                start = timezone.make_aware(start, timezone.get_current_timezone())
            if timezone.is_naive(end):
                end = timezone.make_aware(end, timezone.get_current_timezone())
            if end < start:
                end = start + timezone.timedelta(hours=1)
            actual = max(1, (end - start).days)
            self.actual_days = actual
            result = calculate_stage_performance(self.stage.planned_days, actual)
            self.performance = result['performance']
            self.delay_days = result['delay_days']
            self.saved_days = result['saved_days']
            self.efficiency = result['efficiency']
        super().save(*args, **kwargs)
        self.ncr.update_status_from_stages()
        self.ncr.update_priority_from_stages()
        if self.ncr.status == 'CLOSED':
            self.ncr._calculate_total_delay_saved()
        self.ncr.update_current_stage()
        sf = ['priority', 'status', 'current_stage_order', 'closed_at']
        if self.ncr.status == 'CLOSED':
            sf += ['total_delay_days', 'total_saved_days']
        self.ncr.save(update_fields=sf)

    def __str__(self):
        return f"{self.ncr.ncr_number} - {self.stage.name}"


class PriorityLevel(models.Model):
    PRIORITY_CHOICES = [
        ('LOW', _('Low')),
        ('MEDIUM', _('Medium')),
        ('HIGH', _('High')),
        ('CRITICAL', _('Critical')),
    ]

    DEFAULT_COLORS_BY_ORDER = ['#198754', '#0DCAF0', '#FFC107', '#DC3545', '#0D6EFD', '#6C757D', '#6610F2', '#20C997', '#E83E8C', '#FD7E14']
    DEFAULT_BADGES_BY_ORDER = ['bg-success', 'bg-info', 'bg-warning text-dark', 'bg-danger', 'bg-primary', 'bg-secondary']

    priority = models.CharField(max_length=20, unique=True, verbose_name=_('Priority'))
    name = models.CharField(max_length=50, verbose_name=_('Name'))
    name_ar = models.CharField(max_length=50, blank=True, verbose_name=_('Arabic Name'))
    min_delay_days = models.IntegerField(default=0, verbose_name=_('Min Delay Days'))
    order = models.IntegerField(default=0, verbose_name=_('Order'))
    color = models.CharField(max_length=7, blank=True, verbose_name=_('Color'))

    class Meta:
        ordering = ['order']
        verbose_name = _('Priority Level')
        verbose_name_plural = _('Priority Levels')

    def __str__(self):
        return f"{self.name} (≥{self.min_delay_days}{_('d')})"

    @property
    def badge_class(self):
        if self.color:
            return ''
        if not self.order:
            return 'bg-secondary'
        idx = min(self.order - 1, len(self.DEFAULT_BADGES_BY_ORDER) - 1)
        return self.DEFAULT_BADGES_BY_ORDER[idx]

    @property
    def chart_color(self):
        if self.color:
            return self.color
        if not self.order:
            return '#6C757D'
        idx = min(self.order - 1, len(self.DEFAULT_COLORS_BY_ORDER) - 1)
        return self.DEFAULT_COLORS_BY_ORDER[idx]

    @property
    def badge_style(self):
        if self.color:
            import re
            safe = self.color if re.match(r'^#[0-9a-fA-F]{6}$', self.color) else ''
            return f'background-color: {safe}; color: #fff' if safe else ''
        return ''

    @classmethod
    def get_priority_for_delay(cls, delay_days, all_stages_completed=False):
        levels = cls.objects.all().order_by('-min_delay_days')
        for level in levels:
            if delay_days >= level.min_delay_days:
                if level.priority == 'LOW' and not all_stages_completed:
                    continue
                return level.priority
        return 'LOW' if all_stages_completed else 'MEDIUM'


class NCRQualityDetails(models.Model):
    DEPARTMENT_CHOICES = [
        ('TECHNICAL', _('Technical')),
        ('OPERATIONS', _('Operations')),
        ('PRODUCTION', _('Production')),
        ('QC', _('Quality Control')),
        ('DESIGN', _('Design')),
        ('CUSTOMER', _('Customer')),
        ('PROJECT', _('Project')),
        ('SALES', _('Sales')),
        ('DELIVERY', _('Delivery')),
        ('MEASUREMENTS', _('Measurements')),
        ('WAREHOUSE', _('Warehouse')),
    ]

    ncr = models.OneToOneField(NCR, on_delete=models.CASCADE, related_name='quality_details')
    desc_1 = models.TextField(blank=True, verbose_name=_('Description 1'))
    desc_2 = models.TextField(blank=True, verbose_name=_('Description 2'))
    desc_3 = models.TextField(blank=True, verbose_name=_('Description 3'))
    desc_4 = models.TextField(blank=True, verbose_name=_('Description 4'))
    desc_5 = models.TextField(blank=True, verbose_name=_('Description 5'))
    desc_6 = models.TextField(blank=True, verbose_name=_('Description 6'))
    desc_7 = models.TextField(blank=True, verbose_name=_('Description 7'))
    desc_8 = models.TextField(blank=True, verbose_name=_('Description 8'))
    desc_9 = models.TextField(blank=True, verbose_name=_('Description 9'))
    desc_10 = models.TextField(blank=True, verbose_name=_('Description 10'))
    desc_11 = models.TextField(blank=True, verbose_name=_('Description 11'))
    desc_12 = models.TextField(blank=True, verbose_name=_('Description 12'))
    desc_13 = models.TextField(blank=True, verbose_name=_('Description 13'))
    desc_14 = models.TextField(blank=True, verbose_name=_('Description 14'))
    desc_15 = models.TextField(blank=True, verbose_name=_('Description 15'))
    material_cost = models.CharField(max_length=100, blank=True, default='', verbose_name=_('Material Cost'))
    responsible_departments = models.CharField(max_length=500, blank=True, verbose_name=_('Responsible Departments'))
    responsible_person = models.CharField(max_length=200, blank=True, verbose_name=_('Responsible Person'))
    quality_manager_approved = models.BooleanField(default=False, verbose_name=_('Quality Manager Approved'))
    quality_manager_approved_at = models.DateTimeField(null=True, blank=True)
    quality_manager_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='quality_approved')
    project_manager_approved = models.BooleanField(default=False, verbose_name=_('Project Manager Approved'))
    project_manager_approved_at = models.DateTimeField(null=True, blank=True)
    project_manager_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='project_approved')
    direct_manager_approved = models.BooleanField(default=False, verbose_name=_('Direct Manager Approved'))
    direct_manager_approved_at = models.DateTimeField(null=True, blank=True)
    direct_manager_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='direct_approved')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('NCR Quality Details')
        verbose_name_plural = _('NCR Quality Details')

    def __str__(self):
        return f"Quality: {self.ncr.ncr_number}"


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('CREATE', _('Create')),
        ('UPDATE', _('Update')),
        ('STATUS_CHANGE', _('Status Change')),
        ('STAGE_COMPLETE', _('Stage Complete')),
        ('COMMENT', _('Comment')),
        ('DELAY_ALERT', _('Delay Alert')),
        ('EARLY_COMPLETION', _('Early Completion')),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    ncr = models.ForeignKey(NCR, on_delete=models.CASCADE, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} - {self.action} - {self.created_at}"
