from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import WorkflowStage, StagePermission, ModulePermission, DashboardPermission, QualityApprovalPermission


@admin.register(WorkflowStage)
class WorkflowStageAdmin(admin.ModelAdmin):
    list_display = ('order', 'name', 'name_ar', 'planned_days', 'is_active')
    list_editable = ('planned_days', 'is_active')
    search_fields = ('name', 'name_ar')


@admin.register(StagePermission)
class StagePermissionAdmin(admin.ModelAdmin):
    list_display = ('stage', 'role', 'can_view', 'can_complete', 'can_assign')
    list_filter = ('stage', 'role', 'can_view', 'can_complete')
    search_fields = ('stage__name', 'role__name')


@admin.register(ModulePermission)
class ModulePermissionAdmin(admin.ModelAdmin):
    list_display = ('role', 'module', 'can_access')
    list_filter = ('module', 'can_access')
    search_fields = ('role__name', 'module')


@admin.register(DashboardPermission)
class DashboardPermissionAdmin(admin.ModelAdmin):
    list_display = ('role', 'widget', 'can_view')
    list_filter = ('widget', 'can_view')
    search_fields = ('role__name', 'widget')


@admin.register(QualityApprovalPermission)
class QualityApprovalPermissionAdmin(admin.ModelAdmin):
    list_display = ('role', 'approval_type', 'can_approve')
    list_filter = ('approval_type', 'can_approve')
    search_fields = ('role__name',)
