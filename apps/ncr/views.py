import io
import openpyxl
from datetime import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, permission_required
from services.access_control import module_access_required
from django.contrib import messages
from django.utils import timezone
from django.utils.translation import gettext as _
from django.db import transaction
from django.db.models import Sum, Q
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.template.loader import get_template
from .models import NCR, NCRStage, AuditLog, PriorityLevel, NCRQualityDetails
from .forms import NCRForm, NCRStageForm
from apps.workflow.models import WorkflowStage, QualityApprovalPermission
from services.security import rate_limit, InputSanitizer, SecurityAudit
from services.filters import _filter_ncrs_by_stage_role, user_can_complete_stage, user_can_assign_stage


def _filter_ncrs(request, ncrs):
    filter_status = request.GET.get('status')
    filter_priority = request.GET.get('priority')
    filter_stage = request.GET.get('stage')
    search = request.GET.get('search')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if filter_status:
        ncrs = ncrs.filter(status=filter_status)
    if filter_priority:
        ncrs = ncrs.filter(priority=filter_priority)
    if filter_stage:
        try:
            stage_order = WorkflowStage.objects.get(id=filter_stage).order
            ncrs = ncrs.filter(current_stage_order=stage_order)
        except WorkflowStage.DoesNotExist:
            pass
    if search:
        ncrs = ncrs.filter(
            Q(ncr_number__icontains=search) | Q(old_number__icontains=search) | Q(project_name__icontains=search) | Q(description__icontains=search)
        )
    if date_from:
        ncrs = ncrs.filter(created_at__date__gte=date_from)
    if date_to:
        ncrs = ncrs.filter(created_at__date__lte=date_to)
    return ncrs


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('NCR_LIST')
def ncr_list(request):
    ncrs = _filter_ncrs_by_stage_role(NCR.objects.select_related('engineer'), request.user)
    ncrs = _filter_ncrs(request, ncrs)
    filter_status = request.GET.get('status')
    filter_priority = request.GET.get('priority')
    filter_stage = request.GET.get('stage')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    sort_by = request.GET.get('sort', 'created_at')
    sort_dir = request.GET.get('dir', 'desc')
    sort_field = sort_by if sort_by in ('ncr_number', 'old_number', 'project_name', 'priority', 'status', 'engineer__name', 'created_at', 'closed_at', 'discovery_date', 'current_stage_order') else 'created_at'
    if sort_dir == 'asc':
        ncrs = ncrs.order_by(sort_field)
    else:
        ncrs = ncrs.order_by('-' + sort_field)
    paginator = Paginator(ncrs, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    stages = WorkflowStage.objects.filter(is_active=True)
    return render(request, 'ncr/ncr_list.html', {
        'page_obj': page_obj,
        'ncrs': page_obj.object_list,
        'filter_status': filter_status,
        'filter_priority': filter_priority,
        'filter_stage': filter_stage,
        'date_from': date_from,
        'date_to': date_to,
        'stages': stages,
        'priority_levels': PriorityLevel.objects.all(),
    })


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('NCR_LIST')
def ncr_detail(request, pk):
    qs = _filter_ncrs_by_stage_role(
        NCR.objects.select_related('engineer', 'created_by').prefetch_related(
            'stages__stage', 'audit_logs__user'
        ),
        request.user
    )
    ncr = get_object_or_404(qs, pk=pk)
    stage_form = NCRStageForm()
    # Permission info per stage for template
    stage_perms = {}
    for s in ncr.stages.all():
        stage_perms[s.pk] = {
            'can_complete': user_can_complete_stage(request.user, s.stage),
            'can_assign': user_can_assign_stage(request.user, s.stage),
        }
    return render(request, 'ncr/ncr_detail.html', {
        'ncr': ncr,
        'stage_form': stage_form,
        'stage_perms': stage_perms,
    })


@login_required
@permission_required('ncr.add_ncr', raise_exception=True)
def ncr_create(request):
    if request.method == 'POST':
        form = NCRForm(request.POST)
        if form.is_valid():
            ncr = form.save(commit=False)
            ncr.created_by = request.user
            ncr.save()
            stages = WorkflowStage.objects.filter(is_active=True).order_by('order')
            for ws in stages:
                NCRStage.objects.create(ncr=ncr, stage=ws)
            AuditLog.objects.create(
                user=request.user, ncr=ncr, action='CREATE',
                description=_('NCR %(ncr_number)s created') % {'ncr_number': ncr.ncr_number}
            )
            messages.success(request, _('NCR %(ncr_number)s created') % {'ncr_number': ncr.ncr_number})
            return redirect('ncr:detail', pk=ncr.pk)
    else:
        form = NCRForm()
    return render(request, 'ncr/ncr_form.html', {
        'form': form, 'title': _('Create NCR')
    })


@login_required
@permission_required('ncr.change_ncr', raise_exception=True)
def ncr_update(request, pk):
    ncr = get_object_or_404(NCR.objects.select_related('engineer'), pk=pk)
    if request.method == 'POST':
        form = NCRForm(request.POST, instance=ncr)
        if form.is_valid():
            form.save()
            AuditLog.objects.create(
                user=request.user, ncr=ncr, action='UPDATE',
                description=_('NCR %(ncr_number)s updated') % {'ncr_number': ncr.ncr_number}
            )
            messages.success(request, _('NCR updated'))
            return redirect('ncr:detail', pk=ncr.pk)
    else:
        form = NCRForm(instance=ncr)
    return render(request, 'ncr/ncr_form.html', {
        'form': form, 'title': _('Edit NCR')
    })


@login_required
@permission_required('ncr.change_ncr', raise_exception=True)
def ncr_complete_stage(request, ncr_pk, stage_pk):
    ncr_stage = get_object_or_404(NCRStage, ncr_id=ncr_pk, pk=stage_pk)
    if not user_can_complete_stage(request.user, ncr_stage.stage):
        messages.error(request, _('You do not have permission to complete this stage'))
        return redirect('ncr:detail', pk=ncr_pk)
    if request.method == 'POST':
        form = NCRStageForm(request.POST, instance=ncr_stage)
        if form.is_valid():
            fs = form.save(commit=False)
            fs.is_completed = True
            fs.assigned_to = request.user
            fs.save()
            if fs.delay_days > 0:
                AuditLog.objects.create(
                    user=request.user, ncr=ncr_stage.ncr, action='DELAY_ALERT',
                    description=_('Stage %(stage)s delayed by %(days)d day(s)') % {
                        'stage': ncr_stage.stage.display_name(), 'days': fs.delay_days
                    }
                )
            else:
                AuditLog.objects.create(
                    user=request.user, ncr=ncr_stage.ncr, action='EARLY_COMPLETION',
                    description=_('Stage %(stage)s completed early/saved %(days)d day(s)') % {
                        'stage': ncr_stage.stage.display_name(), 'days': abs(fs.saved_days)
                    }
                )
            messages.success(request, _('Stage %(stage)s completed') % {'stage': ncr_stage.stage.display_name()})
            return redirect('ncr:detail', pk=ncr_pk)
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, _('%(stage)s - %(field)s: %(error)s') % {'stage': ncr_stage.stage.display_name(), 'field': field, 'error': error})
        return redirect('ncr:detail', pk=ncr_pk)
    else:
        form = NCRStageForm(instance=ncr_stage)
    return render(request, 'ncr/ncr_form.html', {
        'form': form, 'title': _('Complete Stage: %s') % ncr_stage.stage.display_name()
    })


@login_required
@rate_limit
def ncr_check_duplicate(request):
    old_number = request.GET.get('old_number', '').strip()
    project_name = request.GET.get('project_name', '').strip()
    ncr_number = request.GET.get('ncr_number', '').strip()
    exclude_pk = request.GET.get('exclude', '')
    q = Q()
    if old_number:
        q |= Q(old_number__iexact=old_number)
    if project_name:
        q |= Q(project_name__iexact=project_name)
    if ncr_number:
        q |= Q(ncr_number__iexact=ncr_number)
    if not q:
        return JsonResponse({'exists': False, 'matches': []})
    duplicates = NCR.objects.filter(q)
    if exclude_pk and exclude_pk.isdigit():
        duplicates = duplicates.exclude(pk=int(exclude_pk))
    matches = [{'pk': n.pk, 'ncr': n.ncr_number, 'old_number': n.old_number, 'project': n.project_name} for n in duplicates[:5]]
    return JsonResponse({'exists': len(matches) > 0, 'matches': matches})


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
def ncr_quality_details(request, pk):
    ncr = get_object_or_404(NCR, pk=pk)
    quality, _ = NCRQualityDetails.objects.get_or_create(ncr_id=ncr.pk)

    # Determine which approvals this user can toggle (role OR user level)
    approval_perms = {}
    if request.user.is_staff:
        for a in ['QUALITY_MANAGER', 'PROJECT_MANAGER', 'DIRECT_MANAGER']:
            approval_perms[a] = True
    else:
        for ap in QualityApprovalPermission.objects.filter(role=request.user.role, can_approve=True):
            approval_perms[ap.approval_type] = True
        if request.user.can_approve_quality:
            approval_perms['QUALITY_MANAGER'] = True
        if request.user.can_approve_project:
            approval_perms['PROJECT_MANAGER'] = True
        if request.user.can_approve_direct:
            approval_perms['DIRECT_MANAGER'] = True

    can_edit = request.user.is_staff or request.user.can_edit_quality_details
    has_any_approval = any(approval_perms.values())

    if request.method == 'POST':
        if not can_edit and not has_any_approval:
            messages.error(request, _('You do not have permission to edit'))
            return redirect('ncr:quality_details', pk=pk)

        # Save edit fields only if user has edit permission
        if can_edit:
            for i in range(1, 16):
                setattr(quality, f'desc_{i}', request.POST.get(f'desc_{i}', ''))
            quality.material_cost = (request.POST.get('material_cost') or '').strip()
            departments = request.POST.getlist('responsible_departments')
            quality.responsible_departments = ','.join(departments)
        else:
            quality.refresh_from_db()

        # Approval toggles — only if user has permission
        if approval_perms.get('QUALITY_MANAGER'):
            if request.POST.get('quality_manager_approved'):
                quality.quality_manager_approved = True
                quality.quality_manager_approved_at = timezone.now()
                quality.quality_manager_approved_by = request.user
            else:
                quality.quality_manager_approved = False
                quality.quality_manager_approved_at = None
                quality.quality_manager_approved_by = None

        if approval_perms.get('PROJECT_MANAGER'):
            if request.POST.get('project_manager_approved'):
                quality.project_manager_approved = True
                quality.project_manager_approved_at = timezone.now()
                quality.project_manager_approved_by = request.user
            else:
                quality.project_manager_approved = False
                quality.project_manager_approved_at = None
                quality.project_manager_approved_by = None

        if approval_perms.get('DIRECT_MANAGER'):
            if request.POST.get('direct_manager_approved'):
                quality.direct_manager_approved = True
                quality.direct_manager_approved_at = timezone.now()
                quality.direct_manager_approved_by = request.user
            else:
                quality.direct_manager_approved = False
                quality.direct_manager_approved_at = None
                quality.direct_manager_approved_by = None

        quality.save()
        messages.success(request, _('Quality details saved successfully'))
        return redirect('ncr:quality_details', pk=pk)

    selected_deps = [d.strip() for d in quality.responsible_departments.split(',') if d.strip()]
    desc_list = [getattr(quality, f'desc_{i}', '') for i in range(1, 16)]
    return render(request, 'ncr/ncr_quality.html', {
        'ncr': ncr,
        'quality': quality,
        'selected_deps': selected_deps,
        'desc_list': desc_list,
        'DEPARTMENT_CHOICES': NCRQualityDetails.DEPARTMENT_CHOICES,
        'approval_perms': approval_perms,
        'can_edit': can_edit,
        'has_any_approval': has_any_approval,
    })


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('NCR_LIST')
def ncr_export_excel(request):
    from datetime import date as dt_date, datetime
    ncrs = _filter_ncrs_by_stage_role(NCR.objects.select_related('engineer'), request.user)
    ncrs = _filter_ncrs(request, ncrs)
    all_stages = WorkflowStage.objects.filter(is_active=True).order_by('order')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'NCRs'
    headers = [
        'رقم NCR', 'رقم العقد', 'المشروع / العميل', 'المرحلة الحالية',
    ]
    for s in all_stages:
        name = s.name_ar or s.name
        headers.append(f'بداية {name}')
        headers.append(f'نهاية {name}')
    headers += [
        'إجمالي الأيام المخططة', 'إجمالي الأيام الفعلية', 'تأخير / توفير',
        'تاريخ الاكتشاف', 'تم الإنشاء', 'تاريخ الانتهاء',
        'الأولوية', 'الحالة', 'المهندس',
    ]
    ws.append(headers)

    stage_dict = {s.pk: s for s in all_stages}
    for ncr in ncrs:
        ncr_stages = {ns.stage_id: ns for ns in ncr.stages.all()}
        row = [
            ncr.ncr_number, ncr.old_number or '', ncr.project_name,
            ncr.get_current_stage_name(),
        ]
        for s in all_stages:
            ns = ncr_stages.get(s.pk)
            if ns and ns.start_date:
                row.append(ns.start_date.strftime('%Y-%m-%d'))
            else:
                row.append('')
            if ns and ns.end_date:
                row.append(ns.end_date.strftime('%Y-%m-%d'))
            else:
                row.append('')

        total_planned = ncr.stages.aggregate(total=Sum('stage__planned_days'))['total'] or 0
        today = dt_date.today()
        if ncr.discovery_date:
            last_end = ncr.stages.filter(is_completed=True, end_date__isnull=False).order_by('-end_date').first()
            if last_end:
                end = last_end.end_date
                if isinstance(end, datetime):
                    end = end.date()
            else:
                end = today
            total_actual = max(1, (end - ncr.discovery_date).days)
        else:
            total_actual = 0
        delay_saved = '-'
        if total_planned and total_actual:
            if total_actual > total_planned:
                delay_saved = f'+{total_actual - total_planned}'
            elif total_actual < total_planned:
                delay_saved = f'-{total_planned - total_actual}'

        row += [
            total_planned, total_actual, delay_saved,
            str(ncr.discovery_date or ''),
            ncr.created_at.strftime('%Y-%m-%d') if ncr.created_at else '',
            ncr.closed_at.strftime('%Y-%m-%d') if ncr.closed_at else '',
            ncr.priority_display, ncr.get_status_display(),
            ncr.engineer.name if ncr.engineer else '',
        ]
        ws.append(row)
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=ncrs.xlsx'
    wb.save(response)
    return response


@login_required
@permission_required('ncr.add_ncr', raise_exception=True)
def ncr_import_excel(request):
    if request.method == 'POST' and request.FILES.get('file'):
        file = request.FILES['file']
        if not file.name.lower().endswith(('.xlsx', '.xls')):
            messages.error(request, _('Please upload an Excel file (.xlsx or .xls)'))
            return redirect('ncr:list')
        try:
            wb = openpyxl.load_workbook(file)
        except Exception as e:
            messages.error(request, _('Invalid Excel file: %(error)s') % {'error': str(e)})
            return redirect('ncr:list')
        ws = wb.active
        if ws is None:
            messages.error(request, _('Excel file has no sheets'))
            return redirect('ncr:list')
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        imported = 0
        with transaction.atomic():
            for row in rows:
                if not row or len(row) < 3:
                    continue
                ncr_number = str(row[0]).strip() if row[0] else ''
                if not ncr_number:
                    continue
                old_number = str(row[1]) if row[1] and str(row[1]) != 'None' else ''
                project_name = str(row[2]) if row[2] else ''
                current_stage_name = str(row[3]) if len(row) > 3 and row[3] else ''
                stage_start_val = row[4] if len(row) > 4 and row[4] else None
                stage_end_val = row[5] if len(row) > 5 and row[5] else None
                engineer_name = str(row[14]) if len(row) > 14 and row[14] else ''
                discovery_val = row[9] if len(row) > 9 and row[9] else None
                created_date = row[10] if len(row) > 10 and row[10] else None
                if NCR.objects.filter(ncr_number=ncr_number).exists():
                    continue
                engineer = None
                if engineer_name:
                    from apps.ncr.models import Engineer
                    engineer = Engineer.objects.filter(name__iexact=engineer_name).first()

                from datetime import datetime

                discovery_date = None
                if discovery_val:
                    if isinstance(discovery_val, datetime):
                        discovery_date = discovery_val.date()
                    elif isinstance(discovery_val, str):
                        try:
                            discovery_date = datetime.strptime(discovery_val.strip(), '%Y-%m-%d').date()
                        except ValueError:
                            pass

                ncr = NCR.objects.create(
                    ncr_number=ncr_number, old_number=old_number,
                    project_name=project_name, engineer=engineer,
                    discovery_date=discovery_date, created_by=request.user
                )
                if created_date:
                    if isinstance(created_date, datetime):
                        NCR.objects.filter(pk=ncr.pk).update(created_at=created_date)
                    elif isinstance(created_date, str):
                        try:
                            dt = datetime.strptime(created_date.strip(), '%Y-%m-%d')
                            NCR.objects.filter(pk=ncr.pk).update(created_at=dt)
                        except ValueError:
                            pass
                stages = WorkflowStage.objects.filter(is_active=True).order_by('order')
                for ws in stages:
                    NCRStage.objects.create(ncr=ncr, stage=ws)

                if current_stage_name:
                    from django.db.models import Q
                    stage_match = WorkflowStage.objects.filter(
                        Q(name__iexact=current_stage_name) | Q(name_ar__iexact=current_stage_name)
                    ).first()
                    if stage_match:
                        NCRStage.objects.filter(
                            ncr=ncr, stage__order__lt=stage_match.order
                        ).update(is_completed=True)
                        current_ncr_stage = NCRStage.objects.filter(ncr=ncr, stage=stage_match).first()
                        if current_ncr_stage:
                            from datetime import datetime as dt_cls
                            if stage_start_val:
                                if isinstance(stage_start_val, dt_cls):
                                    current_ncr_stage.start_date = stage_start_val
                                elif isinstance(stage_start_val, str):
                                    try:
                                        current_ncr_stage.start_date = dt_cls.strptime(stage_start_val.strip(), '%Y-%m-%d')
                                    except ValueError:
                                        pass
                            if stage_end_val:
                                if isinstance(stage_end_val, dt_cls):
                                    current_ncr_stage.end_date = stage_end_val
                                elif isinstance(stage_end_val, str):
                                    try:
                                        current_ncr_stage.end_date = dt_cls.strptime(stage_end_val.strip(), '%Y-%m-%d')
                                    except ValueError:
                                        pass
                            current_ncr_stage.is_completed = True
                            current_ncr_stage.save()
                        ncr.update_priority_from_stages()
                        ncr.update_status_from_stages()
                        ncr.update_current_stage()
                        ncr.save(update_fields=['priority', 'status', 'current_stage_order', 'closed_at'])

                imported += 1
        messages.success(request, _('Imported %(count)s NCRs') % {'count': imported})
        return redirect('ncr:list')
    return redirect('ncr:list')
