from django.db import models
from django.utils.translation import get_language, gettext_lazy as _


class StagePermission(models.Model):
    stage = models.ForeignKey('WorkflowStage', on_delete=models.CASCADE, related_name='role_permissions')
    role = models.ForeignKey('accounts.Role', on_delete=models.CASCADE, verbose_name=_('Role'))
    can_view = models.BooleanField(default=True, verbose_name=_('Can View'))
    can_complete = models.BooleanField(default=False, verbose_name=_('Can Complete'))
    can_assign = models.BooleanField(default=False, verbose_name=_('Can Assign'))

    class Meta:
        unique_together = ('stage', 'role')
        verbose_name = _('Stage Permission')
        verbose_name_plural = _('Stage Permissions')

    def __str__(self):
        return f"{self.stage.name} - {self.role}"


class ModulePermission(models.Model):
    MODULE_CHOICES = [
        ('DASHBOARD', _('Dashboard')),
        ('NCR_LIST', _('NCR List')),
        ('REPORTS', _('Reports')),
    ]
    role = models.ForeignKey('accounts.Role', on_delete=models.CASCADE, verbose_name=_('Role'))
    module = models.CharField(max_length=30, choices=MODULE_CHOICES, verbose_name=_('Module'))
    can_access = models.BooleanField(default=True, verbose_name=_('Can Access'))

    class Meta:
        unique_together = ('role', 'module')
        verbose_name = _('Module Permission')
        verbose_name_plural = _('Module Permissions')

    def __str__(self):
        return f"{self.role} - {self.module}"


class DashboardPermission(models.Model):
    WIDGET_CHOICES = [
        ('RECENT_NCRS', _('Recent NCRs')),
        ('RECENT_ACTIVITY', _('Recent Activity')),
        ('AUDIT_SUMMARY', _('Audit Summary')),
        ('STAGE_PERFORMANCE', _('Stage Performance')),
        ('DELAY_BY_STAGE', _('Delay by Stage (Days)')),
        ('MONTHLY_TREND', _('Monthly Trend')),
        ('BY_STATUS', _('By Status')),
        ('BY_PRIORITY', _('By Priority')),
        ('AVG_EFFICIENCY', _('Average Efficiency')),
        ('DELAYED_STAGES', _('Delayed Stages')),
        ('PRIORITY_CARDS', _('Priority Cards')),
        ('ACTIVE_NCRS', _('Active NCRs')),
    ]
    role = models.ForeignKey('accounts.Role', on_delete=models.CASCADE, verbose_name=_('Role'))
    widget = models.CharField(max_length=30, choices=WIDGET_CHOICES, verbose_name=_('Widget'))
    can_view = models.BooleanField(default=True, verbose_name=_('Can View'))

    class Meta:
        unique_together = ('role', 'widget')
        verbose_name = _('Dashboard Permission')
        verbose_name_plural = _('Dashboard Permissions')

    def __str__(self):
        return f"{self.role} - {self.widget}"


class QualityApprovalPermission(models.Model):
    APPROVAL_CHOICES = [
        ('QUALITY_MANAGER', _('Quality Manager')),
        ('PROJECT_MANAGER', _('Project Manager')),
        ('DIRECT_MANAGER', _('Direct Manager')),
    ]
    role = models.ForeignKey('accounts.Role', on_delete=models.CASCADE, verbose_name=_('Role'))
    approval_type = models.CharField(max_length=30, choices=APPROVAL_CHOICES, verbose_name=_('Approval Type'))
    can_approve = models.BooleanField(default=False, verbose_name=_('Can Approve'))

    class Meta:
        unique_together = ('role', 'approval_type')
        verbose_name = _('Quality Approval Permission')
        verbose_name_plural = _('Quality Approval Permissions')

    def __str__(self):
        return f"{self.role} - {self.approval_type}"


class WorkflowStage(models.Model):
    name = models.CharField(max_length=100)
    name_ar = models.CharField(max_length=100, blank=True, help_text=_("Arabic name"))
    planned_days = models.IntegerField(help_text=_("Planned duration in days"))
    order = models.IntegerField(unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    assigned_roles = models.CharField(max_length=255, blank=True, help_text=_("Comma-separated role codes (e.g. QUALITY,TECHNICAL). Leave blank for all roles."))

    class Meta:
        ordering = ['order']

    def display_name(self):
        if get_language() == 'ar':
            return self.name_ar or self.name
        return self.name

    def is_visible_to_role(self, role_code):
        if not self.assigned_roles:
            return True
        return role_code in [r.strip() for r in self.assigned_roles.split(',')]

    def __str__(self):
        return f"{self.name} ({self.planned_days} {_('days')})"
