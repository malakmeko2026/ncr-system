from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import User, Role, UserPermissionOverride


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'name_ar', 'is_active', 'order')
    list_editable = ('is_active', 'order')
    search_fields = ('code', 'name', 'name_ar')


class UserPermissionOverrideInline(admin.TabularInline):
    model = UserPermissionOverride
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'role', 'department', 'phone', 'is_active')
    list_filter = ('role', 'is_active', 'department')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    inlines = [UserPermissionOverrideInline]
    fieldsets = BaseUserAdmin.fieldsets + (
        (_('NCR Info'), {'fields': ('role', 'phone', 'department')}),
        (_('Approval Permissions'), {'fields': (
            'can_approve_quality', 'can_approve_project',
            'can_approve_direct', 'can_edit_quality_details'
        )}),
    )


@admin.register(UserPermissionOverride)
class UserPermissionOverrideAdmin(admin.ModelAdmin):
    list_display = ('user', 'category', 'key', 'value')
    list_filter = ('category', 'value')
    search_fields = ('user__username', 'key')
