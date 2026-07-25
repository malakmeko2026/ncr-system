from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.utils.translation import gettext as _
from django.db.models import Count, Max as MaxAgg, Q
from apps.accounts.models import User, Role
from apps.workflow.models import (
    WorkflowStage, StagePermission, ModulePermission,
    DashboardPermission, QualityApprovalPermission
)
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission, Group
from apps.ncr.models import NCR


@staff_member_required
def permissions_list(request):
    search = request.GET.get('q', '').strip()

    roles = Role.objects.all().order_by('order', 'code')

    # Module permissions matrix
    module_perms = {}
    for mp in ModulePermission.objects.select_related('role').all():
        module_perms.setdefault(mp.role.code, {})[mp.module] = mp.can_access

    # Dashboard permissions matrix
    dashboard_perms = {}
    for dp in DashboardPermission.objects.select_related('role').all():
        dashboard_perms.setdefault(dp.role.code, {})[dp.widget] = dp.can_view

    # Stage permissions matrix
    stages_qs = WorkflowStage.objects.filter(is_active=True)
    stage_perms = {}
    for stage in stages_qs:
        stage_perms[stage.pk] = {}
        for sp in StagePermission.objects.filter(stage=stage).select_related('role'):
            stage_perms[stage.pk][sp.role.code] = {
                'view': sp.can_view, 'complete': sp.can_complete, 'assign': sp.can_assign,
            }

    # Approval permissions matrix
    approval_perms = {}
    for ap in QualityApprovalPermission.objects.select_related('role').all():
        approval_perms.setdefault(ap.role.code, {})[ap.approval_type] = ap.can_approve

    # Role stats
    role_stats = {}
    for role in roles:
        role_stats[role.code] = {'users': User.objects.filter(role=role).count()}

    # Users with search
    users_qs = User.objects.select_related('role').order_by('-date_joined')
    if search:
        users_qs = users_qs.filter(
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search) |
            Q(department__icontains=search)
        )
    users = list(users_qs)

    # Groups
    groups = Group.objects.annotate(user_count=Count('user')).order_by('name')
    perms_all = Permission.objects.select_related('content_type').order_by('content_type__model', 'codename')

    # Available perms for user permission modal (NCR + WorkflowStage)
    ncr_ct = ContentType.objects.get_for_model(NCR)
    stage_ct = ContentType.objects.get_for_model(WorkflowStage)
    available_perms = Permission.objects.filter(
        content_type__in=[ncr_ct, stage_ct]
    ).select_related('content_type').order_by('content_type__model', 'codename')

    used_role_codes = set(
        User.objects.exclude(role=None).values_list('role__code', flat=True).distinct()
    )

    return render(request, 'settings/permissions.html', {
        'roles': roles,
        'module_perms': module_perms,
        'dashboard_perms': dashboard_perms,
        'stage_perms': stage_perms,
        'approval_perms': approval_perms,
        'role_stats': role_stats,
        'stages': stages_qs,
        'MODULE_CHOICES': ModulePermission.MODULE_CHOICES,
        'DASHBOARD_WIDGET_CHOICES': DashboardPermission.WIDGET_CHOICES,
        'APPROVAL_CHOICES': QualityApprovalPermission.APPROVAL_CHOICES,
        'users': users,
        'groups': groups,
        'perms_all': perms_all,
        'available_perms': available_perms,
        'used_role_codes': used_role_codes,
        'search': search,
    })


@staff_member_required
def role_detail(request, pk):
    role = get_object_or_404(Role, code=pk)
    users = User.objects.filter(role=role).select_related('role')

    # Gather all permissions for this role
    module_perms = {}
    for mp in ModulePermission.objects.filter(role=role):
        module_perms[mp.module] = mp.can_access

    dashboard_perms = {}
    for dp in DashboardPermission.objects.filter(role=role):
        dashboard_perms[dp.widget] = dp.can_view

    approval_perms = {}
    for ap in QualityApprovalPermission.objects.filter(role=role):
        approval_perms[ap.approval_type] = ap.can_approve

    stage_perms = {}
    for sp in StagePermission.objects.filter(role=role).select_related('stage'):
        stage_perms[sp.stage.display_name()] = {
            'view': sp.can_view, 'complete': sp.can_complete, 'assign': sp.can_assign,
        }

    return render(request, 'settings/role_detail.html', {
        'role': role,
        'users': users,
        'user_count': users.count(),
        'module_perms': module_perms,
        'dashboard_perms': dashboard_perms,
        'approval_perms': approval_perms,
        'stage_perms': stage_perms,
        'MODULE_CHOICES': ModulePermission.MODULE_CHOICES,
        'DASHBOARD_WIDGET_CHOICES': DashboardPermission.WIDGET_CHOICES,
        'APPROVAL_CHOICES': QualityApprovalPermission.APPROVAL_CHOICES,
    })


@staff_member_required
def role_create(request):
    if request.method == 'POST':
        code = request.POST.get('code', '').strip().upper()
        name = request.POST.get('name', '').strip()
        name_ar = request.POST.get('name_ar', '').strip()
        if not code or not name:
            messages.error(request, _('Code and Name are required'))
            return redirect('settings:permissions')
        if Role.objects.filter(code=code).exists():
            messages.warning(request, _('Role "%(code)s" already exists') % {'code': code})
            return redirect('settings:permissions')
        max_order = Role.objects.aggregate(MaxAgg('order'))['order__max'] or 0
        role = Role.objects.create(code=code, name=name, name_ar=name_ar, order=max_order + 1)
        # Auto-create permission records for this role
        for module_key, _ in ModulePermission.MODULE_CHOICES:
            ModulePermission.objects.create(role=role, module=module_key, can_access=True)
        for widget_key, _ in DashboardPermission.WIDGET_CHOICES:
            DashboardPermission.objects.create(role=role, widget=widget_key, can_view=True)
        for stage in WorkflowStage.objects.filter(is_active=True):
            StagePermission.objects.create(stage=stage, role=role, can_view=True, can_complete=False, can_assign=False)
        for approval_key, _ in QualityApprovalPermission.APPROVAL_CHOICES:
            QualityApprovalPermission.objects.create(role=role, approval_type=approval_key, can_approve=False)
        messages.success(request, _('Role "%(name)s" created with default permissions') % {'name': name})
    return redirect('settings:permissions')


@staff_member_required
def role_update(request, pk):
    role = get_object_or_404(Role, code=pk)
    if request.method == 'POST':
        role.name = request.POST.get('name', '').strip()
        role.name_ar = request.POST.get('name_ar', '').strip()
        role.is_active = request.POST.get('is_active') == 'on'
        try:
            role.order = int(request.POST.get('order', 0))
        except (TypeError, ValueError):
            pass
        role.save()
        messages.success(request, _('Role "%(name)s" updated') % {'name': role.name})
    return redirect('settings:role_detail', pk=role.code)


@staff_member_required
def role_delete(request, pk):
    role = get_object_or_404(Role, code=pk)
    if request.method == 'POST':
        user_count = User.objects.filter(role=role).count()
        if user_count:
            messages.error(request, _('Cannot delete role "%(name)s": assigned to %(count)d user(s).') % {
                'name': role.name, 'count': user_count
            })
            return redirect('settings:role_detail', pk=role.code)
        name = role.name
        role.delete()
        messages.success(request, _('Role "%(name)s" deleted') % {'name': name})
    return redirect('settings:permissions')


@staff_member_required
def update_stage_permissions(request):
    if request.method == 'POST':
        roles = list(Role.objects.all())
        stages = list(WorkflowStage.objects.filter(is_active=True))
        updated = 0
        for stage in stages:
            for role in roles:
                can_view = request.POST.get(f'view_{stage.pk}_{role.code}') == 'on'
                can_complete = request.POST.get(f'complete_{stage.pk}_{role.code}') == 'on'
                can_assign = request.POST.get(f'assign_{stage.pk}_{role.code}') == 'on'
                perm, created = StagePermission.objects.get_or_create(stage=stage, role=role)
                if perm.can_view != can_view or perm.can_complete != can_complete or perm.can_assign != can_assign:
                    perm.can_view = can_view
                    perm.can_complete = can_complete
                    perm.can_assign = can_assign
                    perm.save()
                    updated += 1
        if updated:
            messages.success(request, _('Stage permissions updated'))
        else:
            messages.info(request, _('No changes detected'))
    return redirect('settings:permissions')


@staff_member_required
def update_module_permissions(request):
    if request.method == 'POST':
        roles = list(Role.objects.all())
        modules = [m[0] for m in ModulePermission.MODULE_CHOICES]
        updated = 0
        for role in roles:
            for module in modules:
                can_access = request.POST.get(f'access_{role.code}_{module}') == 'on'
                perm, _ = ModulePermission.objects.get_or_create(role=role, module=module)
                if perm.can_access != can_access:
                    perm.can_access = can_access
                    perm.save()
                    updated += 1
        if updated:
            messages.success(request, _('Module permissions updated'))
        else:
            messages.info(request, _('No changes detected'))
    return redirect('settings:permissions')


@staff_member_required
def update_dashboard_permissions(request):
    if request.method == 'POST':
        roles = list(Role.objects.all())
        widgets = [w[0] for w in DashboardPermission.WIDGET_CHOICES]
        updated = 0
        for role in roles:
            for widget in widgets:
                can_view = request.POST.get(f'dash_{role.code}_{widget}') == 'on'
                perm, _ = DashboardPermission.objects.get_or_create(role=role, widget=widget)
                if perm.can_view != can_view:
                    perm.can_view = can_view
                    perm.save()
                    updated += 1
        if updated:
            messages.success(request, _('Dashboard permissions updated'))
        else:
            messages.info(request, _('No changes detected'))
    return redirect('settings:permissions')


@staff_member_required
def update_approval_permissions(request):
    if request.method == 'POST':
        roles = list(Role.objects.all())
        approvals = [a[0] for a in QualityApprovalPermission.APPROVAL_CHOICES]
        updated = 0
        for role in roles:
            for approval in approvals:
                can_approve = request.POST.get(f'apr_{role.code}_{approval}') == 'on'
                perm, _ = QualityApprovalPermission.objects.get_or_create(role=role, approval_type=approval)
                if perm.can_approve != can_approve:
                    perm.can_approve = can_approve
                    perm.save()
                    updated += 1
        if updated:
            messages.success(request, _('Approval permissions updated'))
        else:
            messages.info(request, _('No changes detected'))
    return redirect('settings:permissions')
