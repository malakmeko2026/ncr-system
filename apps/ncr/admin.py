from django.contrib import admin
from .models import NCR, NCRStage, AuditLog


class NCRStageInline(admin.TabularInline):
    model = NCRStage
    extra = 0
    readonly_fields = ('actual_days', 'delay_days', 'saved_days', 'efficiency', 'performance')


@admin.register(NCR)
class NCRAdmin(admin.ModelAdmin):
    list_display = ('ncr_number', 'project_name', 'priority', 'status', 'current_stage_order', 'engineer', 'created_at')
    list_filter = ('status', 'priority')
    search_fields = ('ncr_number', 'project_name',)
    inlines = [NCRStageInline]


@admin.register(NCRStage)
class NCRStageAdmin(admin.ModelAdmin):
    list_display = ('ncr', 'stage', 'performance', 'actual_days', 'delay_days', 'saved_days', 'is_completed')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'ncr', 'created_at')
    list_filter = ('action',)
