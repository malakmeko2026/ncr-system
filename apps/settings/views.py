import os, shutil, platform, sys, django
from datetime import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.utils.translation import gettext as _
from django.utils import timezone
from django.db.models import Count, Sum, Avg, Q
from django.db.models import Max as MaxAgg
from django.conf import settings
from django import forms
from django.http import JsonResponse
from apps.workflow.models import WorkflowStage, StagePermission, ModulePermission, DashboardPermission, QualityApprovalPermission
from apps.ncr.models import NCR, NCRStage, AuditLog, Engineer, PriorityLevel
from apps.accounts.models import User, Role
from apps.accounts.forms import UserRegisterForm
from .models import SystemSetting
from django.contrib.auth.models import Group
from django.core.paginator import Paginator


class EngineerForm(forms.Form):
    name = forms.CharField(label=_('Name'), max_length=100, widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    phone = forms.CharField(label=_('Phone'), max_length=20, required=False, widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))


@staff_member_required
def settings_dashboard(request):
    total_users = User.objects.count()
    total_stages = WorkflowStage.objects.filter(is_active=True).count()
    total_ncrs = NCR.objects.count()
    open_ncrs = NCR.objects.filter(status='OPEN').count()
    in_progress_ncrs = NCR.objects.filter(status='IN_PROGRESS').count()
    closed_ncrs = NCR.objects.filter(status='CLOSED').count()
    delayed_stages = NCRStage.objects.filter(is_completed=True, delay_days__gt=0).count()
    avg_efficiency = NCRStage.objects.filter(is_completed=True).aggregate(Avg('efficiency'))['efficiency__avg'] or 0
    active_users = User.objects.filter(is_active=True).count()

    priority_counts = dict(NCR.objects.values('priority').annotate(count=Count('id')).values_list('priority', 'count'))
    priority_stats = []
    for pl in PriorityLevel.objects.all().order_by('order'):
        cnt = priority_counts.get(pl.priority, 0)
        priority_stats.append({
            'priority': pl.name_ar if pl.name_ar else pl.name,
            'count': cnt,
            'color': pl.chart_color,
        })
    priority_cards = list(reversed(priority_stats))[:2]  # top 2 highest priorities
    status_stats = [
        {'status': dict(NCR.STATUS_CHOICES).get(s['status'], s['status']), 'count': s['count']}
        for s in NCR.objects.values('status').annotate(count=Count('id')).order_by('status')
    ]

    sort_stage = request.GET.get('sort_stage', 'order')
    sort_stage_dir = request.GET.get('dir_stage', 'asc')
    ssf = sort_stage if sort_stage in ('order', 'name', 'name_ar', 'planned_days') else 'order'
    stages = WorkflowStage.objects.filter(is_active=True).order_by(ssf if sort_stage_dir == 'asc' else '-' + ssf)

    sort_user = request.GET.get('sort_user', 'date_joined')
    sort_user_dir = request.GET.get('dir_user', 'desc')
    suf = sort_user if sort_user in ('username', 'first_name', 'last_name', 'email', 'is_active', 'is_staff', 'role__code', 'date_joined') else 'date_joined'
    users = User.objects.all().order_by(suf if sort_user_dir == 'asc' else '-' + suf)

    sort_eng = request.GET.get('sort_eng', 'name')
    sort_eng_dir = request.GET.get('dir_eng', 'asc')
    sef = sort_eng if sort_eng in ('name', 'phone', 'is_active') else 'name'
    engineers = Engineer.objects.filter(is_active=True).order_by(sef if sort_eng_dir == 'asc' else '-' + sef)
    form = UserRegisterForm()
    engineer_form = EngineerForm()
    recent_logs = AuditLog.objects.select_related('user', 'ncr').order_by('-created_at')[:15]

    stage_perf = NCRStage.objects.filter(is_completed=True).values(
        'stage__name', 'stage__name_ar'
    ).annotate(
        total=Count('id'),
        avg_delay=Avg('delay_days'),
        avg_eff=Avg('efficiency')
    ).order_by('stage__order')

    # NCR management list
    all_ncrs = NCR.objects.select_related('engineer', 'created_by').prefetch_related('stages__stage')
    ncr_search = request.GET.get('ncr_search', '').strip()
    if ncr_search:
        all_ncrs = all_ncrs.filter(
            Q(ncr_number__icontains=ncr_search) |
            Q(old_number__icontains=ncr_search) |
            Q(project_name__icontains=ncr_search) |
            Q(engineer__name__icontains=ncr_search)
        )
    sort_by = request.GET.get('sort', 'created_at')
    sort_dir = request.GET.get('dir', 'desc')
    sort_field = sort_by if sort_by in ('ncr_number', 'old_number', 'project_name', 'priority', 'status', 'engineer__name', 'created_at', 'closed_at', 'discovery_date', 'current_stage_order') else 'created_at'
    if sort_dir == 'asc':
        all_ncrs = all_ncrs.order_by(sort_field)
    else:
        all_ncrs = all_ncrs.order_by('-' + sort_field)
    all_ncrs = all_ncrs[:100]



    # All NCR actions for audit log quick stats
    audit_action_counts = dict(AuditLog.objects.values('action').annotate(count=Count('id')).values_list('action', 'count'))

    from django.contrib.sessions.models import Session
    session_count = Session.objects.count()

    backup_dir = os.path.join(settings.BASE_DIR, 'backups')
    backups = []
    if os.path.exists(backup_dir):
        for f in sorted(os.listdir(backup_dir), reverse=True)[:20]:
            fp = os.path.join(backup_dir, f)
            if os.path.isfile(fp) and (f.endswith('.db') or f.endswith('.sql')):
                size = os.path.getsize(fp)
                mtime = datetime.fromtimestamp(os.path.getmtime(fp), tz=timezone.get_current_timezone())
                backups.append({'name': f, 'size': size, 'modified': mtime})

    return render(request, 'settings/settings_list.html', {
        'total_users': total_users,
        'total_stages': total_stages,
        'total_ncrs': total_ncrs,
        'open_ncrs': open_ncrs,
        'in_progress_ncrs': in_progress_ncrs,
        'closed_ncrs': closed_ncrs,
        'delayed_stages': delayed_stages,
        'avg_efficiency': round(avg_efficiency, 1),
        'active_users': active_users,
        'priority_stats': priority_stats,
        'priority_cards': priority_cards,
        'status_stats': status_stats,
        'stages': stages,
        'users': users,
        'form': form,

        'recent_logs': recent_logs,
        'stage_perf': stage_perf,
        'all_ncrs': all_ncrs,
        'engineers': engineers,
        'engineer_form': engineer_form,
        'py_version': platform.python_version(),
        'dj_version': django.get_version(),
        'backups': backups,
        'priority_levels': PriorityLevel.objects.all(),
        'roles': Role.objects.all(),

        'audit_action_counts': audit_action_counts,
        'maintenance_mode': SystemSetting.get('maintenance_mode', '0'),
        'session_count': session_count,
    })


@staff_member_required
def stage_update(request, pk):
    stage = get_object_or_404(WorkflowStage, pk=pk)
    if request.method == 'POST':
        stage.name = request.POST.get('name') or ''
        stage.name_ar = request.POST.get('name_ar') or ''
        stage.assigned_roles = ','.join(request.POST.getlist('assigned_roles')).upper()
        try:
            stage.planned_days = int(request.POST.get('planned_days') or 1)
        except (TypeError, ValueError):
            messages.error(request, _('Invalid planned days value'))
            return redirect('settings:dashboard')
        stage.save()
        messages.success(request, _('Stage "%(name)s" updated successfully') % {'name': stage.display_name()})
    return redirect('settings:dashboard')


@staff_member_required
def stage_create(request):
    if request.method == 'POST':
        name = request.POST.get('name') or ''
        name_ar = request.POST.get('name_ar') or ''
        try:
            planned_days = int(request.POST.get('planned_days', 1))
        except (TypeError, ValueError):
            messages.error(request, _('Invalid planned days value'))
            return redirect('settings:dashboard')
        if not name:
            messages.error(request, _('Stage name is required'))
            return redirect('settings:dashboard')
        max_order = WorkflowStage.objects.aggregate(MaxAgg('order'))['order__max'] or 0
        assigned_roles = ','.join(request.POST.getlist('assigned_roles')).upper()
        stage = WorkflowStage.objects.create(
            name=name, name_ar=name_ar,
            planned_days=planned_days,
            order=max_order + 1, is_active=True,
            assigned_roles=assigned_roles
        )
        # Auto-create view permission for each assigned role
        for role_key in request.POST.getlist('assigned_roles'):
            role_obj = Role.objects.filter(code=role_key.upper()).first()
            if role_obj:
                StagePermission.objects.get_or_create(
                    stage=stage, role=role_obj,
                    defaults={'can_view': True, 'can_complete': True, 'can_assign': False}
                )
        ncr_stages = [
            NCRStage(ncr=ncr, stage=stage, is_completed=(ncr.status == 'CLOSED'))
            for ncr in NCR.objects.iterator()
        ]
        NCRStage.objects.bulk_create(ncr_stages, ignore_conflicts=True)
        messages.success(request, _('Stage "%(name)s" created successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def stage_delete(request, pk):
    stage = get_object_or_404(WorkflowStage, pk=pk)
    if request.method == 'POST':
        name = stage.display_name()
        stage.delete()
        messages.success(request, _('Stage "%(name)s" deleted successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def user_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST' and user != request.user:
        user.is_active = not user.is_active
        user.save()
        status = _('activated') if user.is_active else _('deactivated')
        messages.success(request, _('User "%(name)s" %(status)s') % {'name': user.username, 'status': status})
    return redirect('settings:dashboard')


@staff_member_required
def user_create(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_staff = request.POST.get('is_staff') == 'on'
            user.can_approve_quality = request.POST.get('can_approve_quality') == 'on'
            user.can_approve_project = request.POST.get('can_approve_project') == 'on'
            user.can_approve_direct = request.POST.get('can_approve_direct') == 'on'
            user.can_edit_quality_details = request.POST.get('can_edit_quality_details') == 'on'
            user.set_password(form.cleaned_data['password1'])
            user.save()
            messages.success(request, _('User "%(name)s" created successfully') % {'name': user.username})
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, _('%(field)s: %(error)s') % {'field': field, 'error': error})
    return redirect('settings:dashboard')


@staff_member_required
def user_update(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        if not username:
            messages.error(request, _('Username is required'))
            return redirect('settings:dashboard')
        user.username = username
        user.first_name = (request.POST.get('first_name') or '').strip()
        user.last_name = (request.POST.get('last_name') or '').strip()
        user.email = (request.POST.get('email') or '').strip()
        role_code = request.POST.get('role') or ''
        user.role = Role.objects.filter(code=role_code).first() if role_code else None
        user.phone = (request.POST.get('phone') or '').strip()
        user.department = (request.POST.get('department') or '').strip()
        user.is_staff = request.POST.get('is_staff') == 'on'
        user.can_approve_quality = request.POST.get('can_approve_quality') == 'on'
        user.can_approve_project = request.POST.get('can_approve_project') == 'on'
        user.can_approve_direct = request.POST.get('can_approve_direct') == 'on'
        user.can_edit_quality_details = request.POST.get('can_edit_quality_details') == 'on'
        password = request.POST.get('password')
        if password:
            if len(password) < 6:
                messages.error(request, _('Password must be at least 6 characters'))
                return redirect('settings:dashboard')
            user.set_password(password)
        try:
            user.save()
        except Exception as e:
            messages.error(request, _('Failed to update user: %(error)s') % {'error': str(e)})
            return redirect('settings:dashboard')
        messages.success(request, _('User "%(name)s" updated successfully') % {'name': user.username})
    return redirect('settings:dashboard')


@staff_member_required
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST' and user != request.user:
        name = user.username
        user.delete()
        messages.success(request, _('User "%(name)s" deleted successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def user_permission_update(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        perm_ids = request.POST.getlist('permissions')
        valid_ids = [int(pid) for pid in perm_ids if pid.isdigit()]
        from django.contrib.auth.models import Permission
        existing = set(Permission.objects.filter(id__in=valid_ids).values_list('id', flat=True))
        user.user_permissions.set(existing)
        messages.success(request, _('Permissions updated for "%(name)s"') % {'name': user.username})
    return redirect('settings:dashboard')


@staff_member_required
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)

    if request.method == 'POST':
        user.first_name = (request.POST.get('first_name') or '').strip()
        user.last_name = (request.POST.get('last_name') or '').strip()
        user.email = (request.POST.get('email') or '').strip()
        role_code = request.POST.get('role') or ''
        user.role = Role.objects.filter(code=role_code).first() if role_code else None
        user.phone = (request.POST.get('phone') or '').strip()
        user.department = (request.POST.get('department') or '').strip()
        user.is_staff = request.POST.get('is_staff') == 'on'
        user.can_approve_quality = request.POST.get('can_approve_quality') == 'on'
        user.can_approve_project = request.POST.get('can_approve_project') == 'on'
        user.can_approve_direct = request.POST.get('can_approve_direct') == 'on'
        user.can_edit_quality_details = request.POST.get('can_edit_quality_details') == 'on'
        password = request.POST.get('password')
        if password:
            if len(password) < 6:
                messages.error(request, _('Password must be at least 6 characters'))
                return redirect('settings:user_detail', pk=pk)
            user.set_password(password)
        try:
            user.save()
        except Exception as e:
            messages.error(request, _('Failed to update user: %(error)s') % {'error': str(e)})
            return redirect('settings:user_detail', pk=pk)
        messages.success(request, _('User "%(name)s" updated successfully') % {'name': user.username})
        return redirect('settings:user_detail', pk=pk)

    return render(request, 'settings/user_detail.html', {
        'edit_user': user,
        'roles': Role.objects.all(),
        'used_role_codes': set(User.objects.exclude(role=None).values_list('role__code', flat=True).distinct()),
        'APPROVAL_CHOICES': QualityApprovalPermission.APPROVAL_CHOICES,
        'MODULE_CHOICES': ModulePermission.MODULE_CHOICES,
        'DASHBOARD_WIDGET_CHOICES': DashboardPermission.WIDGET_CHOICES,
    })


@staff_member_required
def ncr_edit(request, pk):
    ncr = get_object_or_404(NCR, pk=pk)
    if request.method == 'POST':
        ncr.ncr_number = (request.POST.get('ncr_number') or '').strip()
        ncr.old_number = (request.POST.get('old_number') or '').strip()
        ncr.project_name = (request.POST.get('project_name') or '').strip()
        ncr.description = (request.POST.get('description') or '').strip()
        ncr.priority = request.POST.get('priority') or 'MEDIUM'
        if not ncr.ncr_number or not ncr.project_name:
            messages.error(request, _('NCR number and project name are required'))
            return redirect('settings:dashboard')
        discovery = request.POST.get('discovery_date')
        if discovery:
            from datetime import datetime
            try:
                ncr.discovery_date = datetime.strptime(discovery, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, _('Invalid date format'))
                return redirect('settings:dashboard')
        else:
            ncr.discovery_date = None
        engineer_id = request.POST.get('engineer')
        if engineer_id:
            try:
                ncr.engineer_id = int(engineer_id)
            except (TypeError, ValueError):
                ncr.engineer = None
        else:
            ncr.engineer = None
        ncr.save()
        AuditLog.objects.create(
            user=request.user, ncr=ncr, action='UPDATE',
            description=_('NCR %(ncr_number)s updated from admin panel') % {'ncr_number': ncr.ncr_number}
        )
        messages.success(request, _('NCR "%(ncr)s" updated successfully') % {'ncr': ncr.ncr_number})
    return redirect('settings:dashboard')


@staff_member_required
def ncr_delete(request, pk):
    ncr = get_object_or_404(NCR, pk=pk)
    if request.method == 'POST':
        num = ncr.ncr_number
        ncr.delete()
        messages.success(request, _('NCR "%(ncr)s" deleted successfully') % {'ncr': num})
    return redirect('settings:dashboard')


@staff_member_required
def ncr_stage_list(request, ncr_pk):
    ncr = get_object_or_404(NCR.objects.select_related('engineer'), pk=ncr_pk)
    stages = NCRStage.objects.filter(ncr=ncr).select_related('stage', 'assigned_to').order_by('stage__order')
    users = User.objects.filter(is_active=True)
    if request.method == 'POST':
        stage_pk = request.POST.get('stage_pk')
        action = request.POST.get('action', 'save')
        if stage_pk:
            ncr_stage = get_object_or_404(NCRStage, pk=stage_pk, ncr=ncr)
            if action == 'complete':
                ncr_stage.is_completed = True
                if not ncr_stage.start_date:
                    ncr_stage.start_date = timezone.now()
                if not ncr_stage.end_date:
                    ncr_stage.end_date = timezone.now()
                ncr_stage.save()
                AuditLog.objects.create(
                    user=request.user, ncr=ncr, action='STAGE_COMPLETE',
                    description=_('Stage %(stage)s force-completed from admin panel') % {
                        'stage': ncr_stage.stage.display_name()
                    }
                )
                messages.success(request, _('Stage "%(stage)s" completed') % {'stage': ncr_stage.stage.display_name()})
            elif action == 'revert':
                ncr_stage.is_completed = False
                ncr_stage.actual_days = 0
                ncr_stage.delay_days = 0
                ncr_stage.saved_days = 0
                ncr_stage.efficiency = 0.0
                ncr_stage.performance = 'PENDING'
                ncr_stage.end_date = None
                ncr_stage.save()
                AuditLog.objects.create(
                    user=request.user, ncr=ncr, action='UPDATE',
                    description=_('Stage %(stage)s reverted to pending from admin panel') % {
                        'stage': ncr_stage.stage.display_name()
                    }
                )
                messages.success(request, _('Stage "%(stage)s" reverted to pending') % {'stage': ncr_stage.stage.display_name()})
            else:
                start = request.POST.get('start_date')
                end = request.POST.get('end_date')
                from datetime import datetime
                from django.utils import timezone
                if start:
                    try:
                        ncr_stage.start_date = timezone.make_aware(datetime.strptime(start, '%Y-%m-%dT%H:%M'))
                    except ValueError:
                        messages.error(request, _('Invalid start date format'))
                        return redirect('settings:dashboard')
                if end:
                    try:
                        ncr_stage.end_date = timezone.make_aware(datetime.strptime(end, '%Y-%m-%dT%H:%M'))
                    except ValueError:
                        messages.error(request, _('Invalid end date format'))
                        return redirect('settings:dashboard')
                ncr_stage.remarks = request.POST.get('remarks', '')
                ncr_stage.is_completed = request.POST.get('is_completed') == 'on'
                assigned = request.POST.get('assigned_to')
                if assigned:
                    try:
                        ncr_stage.assigned_to_id = int(assigned)
                    except (TypeError, ValueError):
                        pass
                ncr_stage.save()
                AuditLog.objects.create(
                    user=request.user, ncr=ncr, action='UPDATE',
                    description=_('Stage %(stage)s updated from admin panel') % {
                        'stage': ncr_stage.stage.display_name()
                    }
                )
                messages.success(request, _('Stage updated successfully'))
        return redirect('settings:ncr_stage_list', ncr_pk=ncr_pk)
    return render(request, 'settings/ncr_stages.html', {
        'ncr': ncr,
        'stages': stages,
        'users': users,
    })


@staff_member_required
def system_setting_update(request):
    if request.method == 'POST':
        for key, value in request.POST.items():
            if key.startswith('setting_'):
                setting_key = key[8:]
                SystemSetting.objects.filter(key=setting_key).update(value=value)
        messages.success(request, _('System settings updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def system_setting_create(request):
    if request.method == 'POST':
        key = request.POST.get('key')
        value = request.POST.get('value', '')
        description = request.POST.get('description', '')
        is_public = request.POST.get('is_public') == 'on'
        if key:
            SystemSetting.set(key=key, value=value, description=description, is_public=is_public)
            messages.success(request, _('Setting "%(key)s" created') % {'key': key})
    return redirect('settings:dashboard')


@staff_member_required
def backup_database(request):
    db_engine = settings.DATABASES['default']['ENGINE']
    backup_dir = os.path.join(settings.BASE_DIR, 'backups')
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    if 'sqlite' in db_engine:
        db_path = settings.DATABASES['default']['NAME']
        if not os.path.exists(db_path):
            messages.error(request, _('Database file not found'))
            return redirect('settings:dashboard')
        backup_name = f'ncr_backup_{timestamp}.db'
        backup_path = os.path.join(backup_dir, backup_name)
        shutil.copy2(db_path, backup_path)
    elif 'postgresql' in db_engine:
        backup_name = f'ncr_backup_{timestamp}.sql'
        backup_path = os.path.join(backup_dir, backup_name)
        import subprocess
        db = settings.DATABASES['default']
        env = os.environ.copy()
        env['PGPASSWORD'] = db['PASSWORD']
        try:
            subprocess.run(
                ['pg_dump', '-h', db['HOST'], '-p', db['PORT'],
                 '-U', db['USER'], '-d', db['NAME'], '-f', backup_path],
                env=env, check=True, capture_output=True, timeout=120
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            messages.error(request, _('PostgreSQL backup failed: %(error)s') % {'error': str(e)})
            return redirect('settings:dashboard')
    else:
        messages.error(request, _('Unsupported database engine for backup'))
        return redirect('settings:dashboard')
    from services.security import SecurityAudit
    SecurityAudit.log_security_event(
        request.user.username, 'BACKUP_CREATED',
        f'Backup: {backup_name}', request
    )
    messages.success(request, _('Backup created: %(name)s') % {'name': backup_name})
    return redirect('settings:dashboard')


@staff_member_required
def restore_database(request, filename):
    safe_name = os.path.basename(filename)
    backup_dir = os.path.join(settings.BASE_DIR, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    if not os.path.exists(backup_path) or '..' in filename or '/' in filename or '\\' in filename:
        messages.error(request, _('Invalid or missing backup file'))
        return redirect('settings:dashboard')
    db_engine = settings.DATABASES['default']['ENGINE']
    if 'sqlite' in db_engine:
        if not safe_name.endswith('.db'):
            messages.error(request, _('Invalid backup filename for SQLite'))
            return redirect('settings:dashboard')
        if not safe_name.startswith('ncr_backup_'):
            messages.error(request, _('Invalid backup filename'))
            return redirect('settings:dashboard')
        db_path = settings.DATABASES['default']['NAME']
        try:
            shutil.copy2(backup_path, db_path)
        except Exception as e:
            messages.error(request, _('Restore failed: %(error)s') % {'error': str(e)})
            return redirect('settings:dashboard')
    elif 'postgresql' in db_engine:
        if not safe_name.endswith('.sql'):
            messages.error(request, _('Invalid backup filename for PostgreSQL'))
            return redirect('settings:dashboard')
        if not safe_name.startswith('ncr_backup_'):
            messages.error(request, _('Invalid backup filename'))
            return redirect('settings:dashboard')
        import subprocess
        db = settings.DATABASES['default']
        env = os.environ.copy()
        env['PGPASSWORD'] = db['PASSWORD']
        try:
            subprocess.run(
                ['psql', '-h', db['HOST'], '-p', db['PORT'],
                 '-U', db['USER'], '-d', db['NAME'], '-f', backup_path],
                env=env, check=True, capture_output=True, timeout=300
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            messages.error(request, _('PostgreSQL restore failed: %(error)s') % {'error': str(e)})
            return redirect('settings:dashboard')
    else:
        messages.error(request, _('Unsupported database engine for restore'))
        return redirect('settings:dashboard')
    messages.success(request, _('Database restored from: %(name)s') % {'name': safe_name})
    return redirect('settings:dashboard')


@staff_member_required
def delete_all_data(request):
    if request.method == 'POST':
        confirm = request.POST.get('confirm', '').strip()
        if confirm != 'DELETE':
            messages.error(request, _('Type DELETE to confirm (in capital letters)'))
            return redirect('settings:dashboard')
        if not request.user.is_superuser:
            messages.error(request, _('Only superusers can delete all data'))
            return redirect('settings:dashboard')
        from services.security import SecurityAudit
        SecurityAudit.log_security_event(
            request.user.username, 'DELETE_ALL_DATA',
            f'User deleted all system data', request
        )
        ncr_count = NCR.objects.count()
        NCRStage.objects.all().delete()
        AuditLog.objects.all().delete()
        NCR.objects.all().delete()
        SystemSetting.objects.all().delete()
        messages.success(request, _('All data deleted successfully (%(count)d NCRs removed)') % {'count': ncr_count})
    return redirect('settings:dashboard')


@staff_member_required
def maintenance_mode_toggle(request):
    if request.method == 'POST':
        current = SystemSetting.get('maintenance_mode', '0').strip()
        if current not in ('0', '1'):
            current = '0'
        new_value = '1' if current == '0' else '0'
        SystemSetting.set(
            key='maintenance_mode',
            value=new_value,
            description=_('Enable or disable system maintenance mode'),
            is_public=True,
            category='general'
        )
        status = _('enabled') if new_value == '1' else _('disabled')
        messages.success(request, _('Maintenance mode %(status)s') % {'status': status})
    return redirect('settings:dashboard')


@staff_member_required
def get_system_logs(request):
    lines_count = int(request.GET.get('lines', 50))
    log_path = os.path.join(settings.BASE_DIR, 'logs', 'ncr_system.log')
    logs = []
    if os.path.exists(log_path):
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            all_lines = f.readlines()
            logs = all_lines[-lines_count:]
    return render(request, 'settings/system_logs.html', {
        'logs': logs,
        'log_file': 'ncr_system.log',
    })


@staff_member_required
def clear_system_logs(request):
    if request.method == 'POST':
        log_path = os.path.join(settings.BASE_DIR, 'logs', 'ncr_system.log')
        try:
            open(log_path, 'w').close()
            messages.success(request, _('System logs cleared successfully'))
        except Exception as e:
            messages.error(request, _('Failed to clear logs: %(error)s') % {'error': str(e)})
    return redirect('settings:dashboard')


@staff_member_required
def clear_all_sessions(request):
    if request.method == 'POST':
        from django.contrib.sessions.models import Session
        try:
            count = Session.objects.count()
            Session.objects.all().delete()
            messages.success(request, _('All %(count)d session(s) cleared') % {'count': count})
        except Exception as e:
            messages.error(request, _('Failed to clear sessions: %(error)s') % {'error': str(e)})
    return redirect('settings:dashboard')


@staff_member_required
def database_optimize(request):
    if request.method == 'POST':
        from django.db import connection
        try:
            with connection.cursor() as cursor:
                cursor.execute("VACUUM")
            messages.success(request, _('Database optimized successfully'))
        except Exception as e:
            messages.error(request, _('Optimization failed: %(error)s') % {'error': str(e)})
    return redirect('settings:dashboard')


@staff_member_required
def system_health_check(request):
    from services.system_check import SystemChecker
    checker = SystemChecker()
    report = checker.run_all()
    total = len(checker.passed) + len(checker.warnings) + len(checker.issues)
    return JsonResponse({
        'passed': checker.passed,
        'warnings': checker.warnings,
        'issues': checker.issues,
        'score': round(len(checker.passed) / max(total, 1) * 100, 1),
        'total': total,
    })


@staff_member_required
def download_backup(request, filename):
    safe_name = os.path.basename(filename)
    backup_dir = os.path.join(settings.BASE_DIR, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    if not os.path.exists(backup_path) or '..' in filename or '/' in filename or '\\' in filename:
        messages.error(request, _('Backup file not found'))
        return redirect('settings:dashboard')
    from django.http import FileResponse
    return FileResponse(open(backup_path, 'rb'), as_attachment=True, filename=safe_name)


@staff_member_required
def delete_backup(request, filename):
    safe_name = os.path.basename(filename)
    backup_dir = os.path.join(settings.BASE_DIR, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    if not os.path.exists(backup_path) or '..' in filename or '/' in filename or '\\' in filename:
        messages.error(request, _('Invalid or missing backup file'))
        return redirect('settings:dashboard')
    if not safe_name.startswith('ncr_backup_') or not (safe_name.endswith('.db') or safe_name.endswith('.sql')):
        messages.error(request, _('Invalid backup filename'))
        return redirect('settings:dashboard')
    try:
        os.remove(backup_path)
        messages.success(request, _('Backup deleted: %(name)s') % {'name': safe_name})
    except Exception as e:
        messages.error(request, _('Deletion failed: %(error)s') % {'error': str(e)})
    return redirect('settings:dashboard')


@staff_member_required
def engineer_create(request):
    if request.method == 'POST':
        form = EngineerForm(request.POST)
        if form.is_valid():
            Engineer.objects.create(
                name=form.cleaned_data['name'],
                phone=form.cleaned_data.get('phone', ''),
            )
            messages.success(request, _('Engineer "%(name)s" created successfully') % {'name': form.cleaned_data['name']})
    return redirect('settings:dashboard')


@staff_member_required
def engineer_update(request, pk):
    eng = get_object_or_404(Engineer, pk=pk)
    if request.method == 'POST':
        form = EngineerForm(request.POST)
        if form.is_valid():
            eng.name = form.cleaned_data['name']
            eng.phone = form.cleaned_data.get('phone', '')
            eng.save()
            messages.success(request, _('Engineer "%(name)s" updated successfully') % {'name': form.cleaned_data['name']})
    return redirect('settings:dashboard')


@staff_member_required
def engineer_delete(request, pk):
    eng = get_object_or_404(Engineer, pk=pk)
    name = eng.name
    if request.method == 'POST':
        NCR.objects.filter(engineer=eng).update(engineer=None)
        eng.delete()
        messages.success(request, _('Engineer "%(name)s" deleted successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def stage_permissions_update(request):
    if request.method == 'POST':
        for stage in WorkflowStage.objects.filter(is_active=True):
            for role in Role.objects.all():
                role_key = role.code
                can_view = request.POST.get(f'view_{stage.pk}_{role_key}') == 'on'
                can_complete = request.POST.get(f'complete_{stage.pk}_{role_key}') == 'on'
                can_assign = request.POST.get(f'assign_{stage.pk}_{role_key}') == 'on'
                perm, created = StagePermission.objects.get_or_create(
                    stage=stage, role=role,
                    defaults={'can_view': can_view, 'can_complete': can_complete, 'can_assign': can_assign}
                )
                if not created:
                    perm.can_view = can_view
                    perm.can_complete = can_complete
                    perm.can_assign = can_assign
                    perm.save()
        messages.success(request, _('Stage permissions updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def module_permissions_update(request):
    if request.method == 'POST':
        modules = ['DASHBOARD', 'NCR_LIST', 'REPORTS']
        for role in Role.objects.all():
            role_key = role.code
            for module in modules:
                can_access = request.POST.get(f'access_{role_key}_{module}') == 'on'
                perm, created = ModulePermission.objects.get_or_create(
                    role=role, module=module,
                    defaults={'can_access': can_access}
                )
                if not created:
                    perm.can_access = can_access
                    perm.save()
        messages.success(request, _('Module permissions updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def dashboard_permissions_update(request):
    if request.method == 'POST':
        widgets = [w[0] for w in DashboardPermission.WIDGET_CHOICES]
        for role in Role.objects.all():
            role_key = role.code
            for widget in widgets:
                can_view = request.POST.get(f'dash_{role_key}_{widget}') == 'on'
                perm, created = DashboardPermission.objects.get_or_create(
                    role=role, widget=widget,
                    defaults={'can_view': can_view}
                )
                if not created:
                    perm.can_view = can_view
                    perm.save()
        messages.success(request, _('Dashboard permissions updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def approval_permissions_update(request):
    if request.method == 'POST':
        approvals = [a[0] for a in QualityApprovalPermission.APPROVAL_CHOICES]
        for role in Role.objects.all():
            role_key = role.code
            for approval in approvals:
                can_approve = request.POST.get(f'apr_{role_key}_{approval}') == 'on'
                perm, created = QualityApprovalPermission.objects.get_or_create(
                    role=role, approval_type=approval,
                    defaults={'can_approve': can_approve}
                )
                if not created:
                    perm.can_approve = can_approve
                    perm.save()
        messages.success(request, _('Approval permissions updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def audit_log_view(request):
    logs = AuditLog.objects.select_related('user', 'ncr').all()
    action_filter = request.GET.get('action', '')
    user_filter = request.GET.get('user', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    if action_filter:
        logs = logs.filter(action=action_filter)
    if user_filter:
        logs = logs.filter(user__username__icontains=user_filter)
    if date_from:
        logs = logs.filter(created_at__date__gte=date_from)
    if date_to:
        logs = logs.filter(created_at__date__lte=date_to)
    paginator = Paginator(logs, 50)
    page = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'settings/audit_log.html', {
        'logs': page,
        'page_obj': page,
        'action_filter': action_filter,
        'user_filter': user_filter,
        'date_from': date_from,
        'date_to': date_to,
        'action_choices': AuditLog.ACTION_CHOICES,
    })


@staff_member_required
def group_create(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            group, created = Group.objects.get_or_create(name=name)
            if created:
                perm_ids = request.POST.getlist('permissions')
                group.permissions.set(perm_ids)
                messages.success(request, _('Group "%(name)s" created') % {'name': name})
            else:
                messages.error(request, _('Group "%(name)s" already exists') % {'name': name})
        else:
            messages.error(request, _('Group name is required'))
    return redirect('settings:dashboard')


@staff_member_required
def group_update(request, pk):
    group = get_object_or_404(Group, pk=pk)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            group.name = name
            group.save()
            perm_ids = request.POST.getlist('permissions')
            group.permissions.set(perm_ids)
            user_ids = request.POST.getlist('users')
            group.user_set.set(user_ids)
            messages.success(request, _('Group "%(name)s" updated') % {'name': name})
        else:
            messages.error(request, _('Group name is required'))
    return redirect('settings:dashboard')


@staff_member_required
def group_delete(request, pk):
    group = get_object_or_404(Group, pk=pk)
    if request.method == 'POST':
        name = group.name
        group.delete()
        messages.success(request, _('Group "%(name)s" deleted') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def system_settings_bulk_update(request):
    if request.method == 'POST':
        for key, value in request.POST.items():
            if key.startswith('setting_'):
                setting_key = key[8:]
                SystemSetting.objects.filter(key=setting_key).update(value=value)
        messages.success(request, _('System settings updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def priority_update(request):
    if request.method == 'POST':
        for level in PriorityLevel.objects.all():
            min_days = request.POST.get(f'min_days_{level.pk}')
            name = request.POST.get(f'name_{level.pk}')
            name_ar = request.POST.get(f'name_ar_{level.pk}')
            if min_days is not None:
                try:
                    level.min_delay_days = int(min_days)
                except (TypeError, ValueError):
                    messages.error(request, _('Invalid min delay days value'))
                    return redirect('settings:dashboard')
            if name is not None:
                level.name = name
            if name_ar is not None:
                level.name_ar = name_ar
            color = request.POST.get(f'color_{level.pk}', '')
            import re
            if color and re.match(r'^#[0-9a-fA-F]{6}$', color):
                level.color = color
            elif color:
                level.color = ''
            level.save()
        # Recalculate priority for all NCRs based on updated thresholds
        updated = 0
        for ncr in NCR.objects.iterator():
            old = ncr.priority
            ncr.update_priority_from_stages()
            if ncr.priority != old:
                ncr.save(update_fields=['priority'])
                updated += 1
        if updated:
            messages.success(request, _('Priority levels updated. %(count)s NCR(s) reassigned.') % {'count': updated})
        else:
            messages.success(request, _('Priority levels updated successfully'))
    return redirect('settings:dashboard')


@staff_member_required
def priority_create(request):
    if request.method == 'POST':
        priority = request.POST.get('priority')
        name = request.POST.get('name')
        name_ar = request.POST.get('name_ar', '')
        try:
            min_days = int(request.POST.get('min_delay_days', 0))
        except (TypeError, ValueError):
            messages.error(request, _('Invalid min delay days value'))
            return redirect('settings:dashboard')
        color = request.POST.get('color', '')
        import re
        if not re.match(r'^#[0-9a-fA-F]{6}$', color):
            color = ''
        max_order = PriorityLevel.objects.aggregate(MaxAgg('order'))['order__max'] or 0
        PriorityLevel.objects.create(
            priority=priority, name=name, name_ar=name_ar,
            min_delay_days=min_days, order=max_order + 1,
            color=color
        )
        # Recalculate priority for all NCRs based on new thresholds
        updated = 0
        for ncr in NCR.objects.iterator():
            old = ncr.priority
            ncr.update_priority_from_stages()
            if ncr.priority != old:
                ncr.save(update_fields=['priority'])
                updated += 1
        if updated:
            messages.success(request, _('Priority level "%(name)s" created. %(count)s NCR(s) reassigned.') % {'name': name, 'count': updated})
        else:
            messages.success(request, _('Priority level "%(name)s" created successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def priority_delete(request, pk):
    level = get_object_or_404(PriorityLevel, pk=pk)
    name = level.name
    code = level.priority
    level.delete()
    # Recalculate priority for all affected NCRs + all others with new thresholds
    updated = 0
    for ncr in NCR.objects.iterator():
        old = ncr.priority
        ncr.update_priority_from_stages()
        if ncr.priority != old:
            ncr.save(update_fields=['priority'])
            updated += 1
    if updated:
        messages.success(request, _('Priority level "%(name)s" deleted. %(count)s NCR(s) reassigned.') % {'name': name, 'count': updated})
    else:
        messages.success(request, _('Priority level "%(name)s" deleted successfully') % {'name': name})
    return redirect('settings:dashboard')


@staff_member_required
def role_create(request):
    if request.method == 'POST':
        code = request.POST.get('code', '').strip().upper()
        name = request.POST.get('name', '').strip()
        name_ar = request.POST.get('name_ar', '').strip()
        if not code or not name:
            messages.error(request, _('Code and Name are required'))
            return redirect('settings:dashboard')
        max_order = Role.objects.aggregate(MaxAgg('order'))['order__max'] or 0
        Role.objects.get_or_create(
            code=code,
            defaults={'name': name, 'name_ar': name_ar, 'order': max_order + 1}
        )
        messages.success(request, _('Role "%(name)s" created successfully') % {'name': name})
    return redirect('settings:dashboard')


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
        messages.success(request, _('Role "%(name)s" updated successfully') % {'name': role.name})
    return redirect('settings:dashboard')


@staff_member_required
def role_delete(request, pk):
    role = get_object_or_404(Role, code=pk)
    if request.method == 'POST':
        if User.objects.filter(role=role).exists():
            messages.error(request, _('Cannot delete role "%(name)s": it is assigned to existing users.') % {'name': role.name})
            return redirect('settings:dashboard')
        name = role.name
        role.delete()
        messages.success(request, _('Role "%(name)s" deleted successfully') % {'name': name})
    return redirect('settings:dashboard')
