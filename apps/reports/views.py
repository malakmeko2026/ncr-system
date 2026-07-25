from datetime import datetime, date
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse, JsonResponse
from django.template.loader import get_template
from django.utils import timezone
from django.db.models import Count, Avg, Sum, Q, Max, Min
from django.db.models.functions import TruncMonth
from django.core.paginator import Paginator
from django.utils.translation import gettext as _
from apps.ncr.models import NCR, NCRStage, PriorityLevel
from apps.workflow.models import WorkflowStage
from services.filters import _filter_ncrs_by_stage_role
from services.access_control import module_access_required
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


SORTABLE_FIELDS = frozenset({
    'ncr_number', 'old_number', 'project_name', 'priority',
    'status', 'engineer__name', 'created_at', 'closed_at',
    'discovery_date', 'current_stage_order',
})


def _filter_ncrs(request, date_field='created_at'):
    ncrs = _filter_ncrs_by_stage_role(
        NCR.objects.select_related('engineer'), request.user
    )
    status = request.GET.get('status')
    priority = request.GET.get('priority')
    search = request.GET.get('search')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    if status:
        ncrs = ncrs.filter(status=status)
    if priority:
        ncrs = ncrs.filter(priority=priority)
    if search:
        q = search
        ncrs = ncrs.filter(
            Q(ncr_number__icontains=q) |
            Q(project_name__icontains=q) |
            Q(old_number__icontains=q)
        )
    filter_kwargs = {}
    if date_from:
        filter_kwargs[f'{date_field}__gte'] = date_from
    if date_to:
        filter_kwargs[f'{date_field}__lte'] = date_to
    if filter_kwargs:
        ncrs = ncrs.filter(**filter_kwargs)
    return ncrs


def _sort_ncrs(request, ncrs):
    sort_by = request.GET.get('sort', 'created_at')
    sort_dir = request.GET.get('dir', 'desc')
    field = sort_by if sort_by in SORTABLE_FIELDS else 'created_at'
    if sort_dir == 'asc':
        return ncrs.order_by(field)
    return ncrs.order_by('-' + field)


def _compute_kpis(ncrs):
    ncr_ids = ncrs.values('id')
    stage_qs = NCRStage.objects.filter(ncr__in=ncr_ids)

    total = ncrs.count()
    open_count = ncrs.filter(status='OPEN').count()
    in_progress_count = ncrs.filter(status='IN_PROGRESS').count()
    closed_count = ncrs.filter(status='CLOSED').count()
    critical_count = ncrs.filter(priority='CRITICAL').count()
    high_count = ncrs.filter(priority='HIGH').count()

    completed = stage_qs.filter(is_completed=True)
    delayed_stages = completed.filter(delay_days__gt=0).count()
    avg_eff = completed.aggregate(Avg('efficiency'))['efficiency__avg'] or 0
    total_actual = completed.aggregate(Sum('actual_days'))['actual_days__sum'] or 0
    total_planned = completed.aggregate(Sum('stage__planned_days'))['stage__planned_days__sum'] or 0
    overall_eff = round((total_planned / total_actual * 100) if total_actual else 0, 1)

    return {
        'total': total,
        'open_count': open_count,
        'in_progress_count': in_progress_count,
        'closed_count': closed_count,
        'critical_count': critical_count,
        'high_count': high_count,
        'delayed_stages': delayed_stages,
        'avg_efficiency': round(avg_eff, 1),
        'overall_eff': overall_eff,
    }


def _compute_chart_data(ncrs, date_field='created_at'):
    priority_counts = dict(
        ncrs.values('priority').annotate(count=Count('id'))
        .values_list('priority', 'count')
    )
    priority_stats = []
    for pl in PriorityLevel.objects.all().order_by('order'):
        priority_stats.append({
            'priority': pl.name_ar if pl.name_ar else pl.name,
            'count': priority_counts.get(pl.priority, 0),
        })

    status_stats = [
        {'status': dict(NCR.STATUS_CHOICES).get(s['status'], s['status']), 'count': s['count']}
        for s in ncrs.values('status').annotate(count=Count('id')).order_by('status')
    ]

    monthly = list(
        ncrs.annotate(month=TruncMonth(date_field))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )
    for m in monthly:
        m['month'] = m['month'].strftime('%Y-%m') if m['month'] else ''

    return {
        'priority_stats': priority_stats,
        'priority_colors': [p.chart_color for p in PriorityLevel.objects.all().order_by('order')],
        'status_stats': status_stats,
        'monthly_stats': monthly,
    }


def _compute_stage_performance(ncr_ids):
    return list(
        NCRStage.objects.filter(ncr__in=ncr_ids, is_completed=True)
        .values('stage__name', 'stage__name_ar', 'stage__order')
        .annotate(
            total=Count('id'),
            excellent=Count('id', filter=Q(performance='EXCELLENT')),
            good=Count('id', filter=Q(performance='GOOD')),
            delayed=Count('id', filter=Q(performance='DELAYED')),
            avg_eff=Avg('efficiency'),
            total_delay=Sum('delay_days'),
        )
        .order_by('stage__order')
    )


def _compute_engineer_performance(ncrs):
    result = list(
        ncrs.filter(engineer__name__isnull=False)
        .values('engineer__name')
        .annotate(
            count=Count('id'),
            avg_eff=Avg('stages__efficiency', filter=Q(stages__is_completed=True)),
        )
        .order_by('-count')[:5]
    )
    for e in result:
        e['name'] = e['engineer__name'] or '-'
        e['avg_eff'] = round(e['avg_eff'], 1) if e['avg_eff'] else 0
    return result


def _compute_delay_report(ncrs):
    today = timezone.now().date()
    priority_levels = {p.priority: p for p in PriorityLevel.objects.all()}
    report = []

    for ncr in ncrs:
        if not ncr.discovery_date:
            continue
        stages_list = list(ncr.stages.all())
        total_planned = sum(s.stage.planned_days for s in stages_list)
        if not total_planned:
            continue

        max_stage_delay = max((s.delay_days for s in stages_list), default=0)

        last_end = None
        for s in stages_list:
            if s.is_completed and s.end_date:
                d = s.end_date.date() if isinstance(s.end_date, datetime) else s.end_date
                if last_end is None or d > last_end:
                    last_end = d
        end = last_end or today

        total_actual = max(1, (end - ncr.discovery_date).days)
        if total_actual > total_planned:
            delay_days = total_actual - total_planned
            saved_days = 0
        else:
            delay_days = 0
            saved_days = total_planned - total_actual

        max_delay_val = max(delay_days, max_stage_delay)
        eff_code = PriorityLevel.get_priority_for_delay(max_delay_val, False)
        pl = priority_levels.get(eff_code)
        eff_priority = pl.name_ar if pl and pl.name_ar else (pl.name if pl else eff_code)

        report.append({
            'ncr': ncr,
            'total_planned': total_planned,
            'total_actual': total_actual,
            'delay_days': delay_days,
            'saved_days': saved_days,
            'effective_priority': eff_priority,
            'effective_priority_code': eff_code,
            'effective_priority_badge': pl.badge_class if pl else 'bg-secondary',
            'effective_priority_badge_style': pl.badge_style if pl else '',
        })

    return report


def _common_context(ncrs, date_field='created_at'):
    ncrs_list = list(ncrs)
    ncr_ids = {'id__in': [n.id for n in ncrs_list]} if ncrs_list else {'id__in': [0]}
    ncr_ids_qs = NCR.objects.filter(**ncr_ids).values('id')

    context = {}
    context.update(_compute_kpis(ncrs))
    context.update(_compute_chart_data(ncrs, date_field))
    context['stage_perf'] = _compute_stage_performance(ncr_ids_qs)
    context['engineer_perf'] = _compute_engineer_performance(ncrs)
    context['date_range'] = ncrs.aggregate(
        min_date=Min(date_field), max_date=Max(date_field)
    )
    context['status_choices'] = NCR.STATUS_CHOICES
    context['priority_levels'] = PriorityLevel.objects.all()
    return context


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('REPORTS')
def report_list(request):
    ncrs = _sort_ncrs(request, _filter_ncrs(request, date_field='created_at'))

    paginator = Paginator(ncrs, 25)
    page_num = request.GET.get('page', 1)
    ncr_page = paginator.get_page(page_num)

    context = _common_context(ncrs, date_field='created_at')
    context.update({
        'ncrs': ncr_page,
        'ncr_page': ncr_page,
        'active_tab': 'general',
    })
    return render(request, 'reports/report_list.html', context)


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('REPORTS')
def report_discovery(request):
    ncrs = _filter_ncrs_by_stage_role(
        NCR.objects.select_related('engineer'), request.user
    ).filter(discovery_date__isnull=False).prefetch_related('stages__stage')

    default_date_from = ncrs.aggregate(
        min_date=Min('discovery_date')
    )['min_date'] or date.today()
    default_date_to = date.today()

    status = request.GET.get('status')
    priority = request.GET.get('priority')
    search = request.GET.get('search')
    date_from = request.GET.get('date_from') or str(default_date_from)
    date_to = request.GET.get('date_to') or str(default_date_to)

    if status:
        ncrs = ncrs.filter(status=status)
    if priority:
        ncrs = ncrs.filter(priority=priority)
    if search:
        q = search
        ncrs = ncrs.filter(
            Q(ncr_number__icontains=q) |
            Q(project_name__icontains=q) |
            Q(old_number__icontains=q)
        )
    if date_from:
        ncrs = ncrs.filter(discovery_date__gte=date_from)
    if date_to:
        ncrs = ncrs.filter(discovery_date__lte=date_to)

    ncrs = _sort_ncrs(request, ncrs)
    ncrs_list = list(ncrs)
    ncr_ids_list = [n.id for n in ncrs_list]
    ncr_ids = NCR.objects.filter(id__in=ncr_ids_list).values('id') if ncr_ids_list else NCR.objects.none()

    delay_report = _compute_delay_report(ncrs_list)

    paginator = Paginator(ncrs, 25)
    page_num = request.GET.get('page', 1)
    ncr_page = paginator.get_page(page_num)

    context = {
        'total': len(ncrs_list),
        'open_count': sum(1 for n in ncrs_list if n.status == 'OPEN'),
        'in_progress_count': sum(1 for n in ncrs_list if n.status == 'IN_PROGRESS'),
        'closed_count': sum(1 for n in ncrs_list if n.status == 'CLOSED'),
        'critical_count': sum(1 for n in ncrs_list if n.priority == 'CRITICAL'),
        'high_count': sum(1 for n in ncrs_list if n.priority == 'HIGH'),
    }
    if ncr_ids_list:
        completed_stages = NCRStage.objects.filter(ncr__in=ncr_ids_list, is_completed=True)
        context['delayed_stages'] = completed_stages.filter(delay_days__gt=0).count()
        avg_eff = completed_stages.aggregate(Avg('efficiency'))['efficiency__avg'] or 0
        total_actual = completed_stages.aggregate(Sum('actual_days'))['actual_days__sum'] or 0
        total_planned = completed_stages.aggregate(Sum('stage__planned_days'))['stage__planned_days__sum'] or 0
        context['avg_efficiency'] = round(avg_eff, 1)
        context['overall_eff'] = round((total_planned / total_actual * 100) if total_actual else 0, 1)
    else:
        context.update({'delayed_stages': 0, 'avg_efficiency': 0, 'overall_eff': 0})

    chart_data = _compute_chart_data(ncrs, date_field='discovery_date')
    context.update(chart_data)
    context['stage_perf'] = _compute_stage_performance(ncr_ids) if ncr_ids_list else []
    context['engineer_perf'] = _compute_engineer_performance(ncrs)
    context['date_range'] = ncrs.aggregate(
        min_date=Min('discovery_date'), max_date=Max('discovery_date')
    )
    context.update({
        'ncrs': ncr_page,
        'ncr_page': ncr_page,
        'delay_report': delay_report,
        'status_choices': NCR.STATUS_CHOICES,
        'priority_levels': PriorityLevel.objects.all(),
        'default_date_from': str(default_date_from),
        'default_date_to': str(default_date_to),
        'active_tab': 'discovery',
    })
    return render(request, 'reports/report_discovery.html', context)


def _get_export_ncrs(request):
    return _filter_ncrs(request)


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('REPORTS')
def export_ncr_pdf(request):
    ncrs = _get_export_ncrs(request)
    template = get_template('reports/ncr_pdf.html')
    html = template.render({'ncrs': ncrs, 'request': request})
    try:
        from xhtml2pdf import pisa
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="ncr_report.pdf"'
        pisa.CreatePDF(html, dest=response)
        return response
    except ImportError:
        return HttpResponse(_('PDF generation is not available (xhtml2pdf)'), status=501)


@login_required
@permission_required('ncr.view_ncr', raise_exception=True)
@module_access_required('REPORTS')
def export_ncr_excel(request):
    ncrs = _get_export_ncrs(request)
    all_stages = WorkflowStage.objects.filter(is_active=True).order_by('order')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'تقرير NCR'

    header_font = Font(bold=True, color='FFFFFF', size=12)
    header_fill = PatternFill(start_color='0D6EFD', end_color='0D6EFD', fill_type='solid')
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )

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

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border

    for row, ncr in enumerate(ncrs, 2):
        ncr_stages = {ns.stage_id: ns for ns in ncr.stages.all()}
        col = 1
        ws.cell(row=row, column=col, value=ncr.ncr_number).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.old_number or '').border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.project_name).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.get_current_stage_name()).border = thin_border; col += 1

        for s in all_stages:
            ns = ncr_stages.get(s.pk)
            ws.cell(row=row, column=col, value=ns.start_date.strftime('%Y-%m-%d') if ns and ns.start_date else '').border = thin_border; col += 1
            ws.cell(row=row, column=col, value=ns.end_date.strftime('%Y-%m-%d') if ns and ns.end_date else '').border = thin_border; col += 1

        total_planned = ncr.stages.aggregate(total=Sum('stage__planned_days'))['total'] or 0
        today = date.today()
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

        ws.cell(row=row, column=col, value=total_planned).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=total_actual).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=delay_saved).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=str(ncr.discovery_date or '')).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.created_at.strftime('%Y-%m-%d') if ncr.created_at else '').border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.closed_at.strftime('%Y-%m-%d') if ncr.closed_at else '').border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.priority_display).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.get_status_display()).border = thin_border; col += 1
        ws.cell(row=row, column=col, value=ncr.engineer.name if ncr.engineer else '').border = thin_border; col += 1

    for c, w in enumerate([15, 12, 25, 20] + [18, 18] * len(all_stages) + [16, 16, 14, 14, 14, 14, 12, 14, 18], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(c)].width = w

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="ncr_report.xlsx"'
    wb.save(response)
    return response
