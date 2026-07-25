from datetime import datetime
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Count, Avg, Sum, Q
from apps.ncr.models import NCR, NCRStage, PriorityLevel, AuditLog
from apps.workflow.models import DashboardPermission
from apps.accounts.models import UserPermissionOverride
from services.access_control import module_access_required
from services.filters import _filter_ncrs_by_stage_role


@login_required
@module_access_required('DASHBOARD')
def home(request):
    can_view_ncr = request.user.has_perm('ncr.view_ncr')
    # Determine visible dashboard widgets (role default + user override)
    user_widget_overrides = {
        o.key: o.value for o in
        UserPermissionOverride.objects.filter(user=request.user, category='WIDGET')
    }
    visible_widgets = set()
    if request.user.is_staff:
        visible_widgets = {w[0] for w in DashboardPermission.WIDGET_CHOICES}
    else:
        for w_key, _ in DashboardPermission.WIDGET_CHOICES:
            if w_key in user_widget_overrides:
                if user_widget_overrides[w_key]:
                    visible_widgets.add(w_key)
            elif DashboardPermission.objects.filter(
                role=request.user.role, widget=w_key, can_view=True
            ).exists():
                visible_widgets.add(w_key)
    context = {'can_view_ncr': can_view_ncr, 'visible_widgets': visible_widgets}
    if can_view_ncr:
        base_ncrs = _filter_ncrs_by_stage_role(NCR.objects, request.user)
        total_ncr = base_ncrs.count()
        open_ncr = base_ncrs.filter(status='OPEN').count()
        in_progress_ncr = base_ncrs.filter(status='IN_PROGRESS').count()
        closed_ncr = base_ncrs.filter(status='CLOSED').count()
        open_in_progress_ncr = open_ncr + in_progress_ncr
        delayed_stages = NCRStage.objects.filter(
            ncr__in=base_ncrs, performance='DELAYED'
        ).count()

        total_stages = NCRStage.objects.filter(ncr__in=base_ncrs, is_completed=True)
        avg_efficiency = total_stages.aggregate(avg=Avg('efficiency'))['avg'] or 0

        priority_counts = dict(base_ncrs.values('priority').annotate(count=Count('id')).values_list('priority', 'count'))
        priority_stats = []
        for pl in PriorityLevel.objects.all().order_by('order'):
            cnt = priority_counts.get(pl.priority, 0)
            priority_stats.append({
                'priority': pl.name_ar if pl.name_ar else pl.name,
                'count': cnt,
                'color': pl.chart_color,
            })
        priority_cards = list(reversed(priority_stats))[:2]

        status_counts = {s['status']: s['count'] for s in base_ncrs.values('status').annotate(count=Count('id'))}
        status_stats = [
            {'status': dict(NCR.STATUS_CHOICES).get(s, s), 'count': status_counts.get(s, 0)}
            for s in ['OPEN', 'IN_PROGRESS', 'CLOSED']
        ]

        all_ncrs = base_ncrs.all()
        monthly_data = {}
        for ncr in all_ncrs:
            key = ncr.created_at.strftime('%Y-%m')
            monthly_data[key] = monthly_data.get(key, 0) + 1
        monthly_ncrs = [{'year': k.split('-')[0], 'month': k.split('-')[1], 'count': v}
                        for k, v in sorted(monthly_data.items())][:12]

        stages_performance = (
            NCRStage.objects.filter(ncr__in=base_ncrs, is_completed=True)
            .values('stage__order', 'stage__name', 'stage__name_ar')
            .annotate(
                total=Count('id'),
                excellent=Count('id', filter=Q(performance='EXCELLENT')),
                good=Count('id', filter=Q(performance='GOOD')),
                delayed=Count('id', filter=Q(performance='DELAYED')),
                avg_efficiency=Avg('efficiency')
            )
        )

        sort_by = request.GET.get('sort', 'created_at')
        sort_dir = request.GET.get('dir', 'desc')
        sort_field = sort_by if sort_by in ('ncr_number', 'old_number', 'project_name', 'priority', 'status', 'engineer__name', 'created_at', 'closed_at', 'discovery_date', 'current_stage_order') else 'created_at'
        recent_ncrs = base_ncrs.select_related('engineer').order_by(
            sort_field if sort_dir == 'asc' else '-' + sort_field
        )[:5]

        stage_delays = (
            NCRStage.objects.filter(ncr__in=base_ncrs, is_completed=True)
            .values('stage__name', 'stage__name_ar')
            .annotate(total_delay=Sum('delay_days'))
            .order_by('-total_delay')
        )

        recent_logs = AuditLog.objects.select_related('user', 'ncr').order_by('-created_at')[:5]
        audit_action_counts = dict(AuditLog.objects.values('action').annotate(count=Count('id')).values_list('action', 'count'))

        context.update({
            'recent_logs': recent_logs,
            'audit_action_counts': audit_action_counts,
            'total_ncr': total_ncr,
            'open_ncr': open_ncr,
            'in_progress_ncr': in_progress_ncr,
            'closed_ncr': closed_ncr,
            'open_in_progress_ncr': open_in_progress_ncr,
            'delayed_stages': delayed_stages,
            'avg_efficiency': round(avg_efficiency, 1),
            'priority_stats': list(priority_stats),
            'priority_cards': list(priority_cards),
            'status_stats': list(status_stats),
            'monthly_ncrs': list(monthly_ncrs),
            'stages_performance': list(stages_performance),
            'recent_ncrs': recent_ncrs,
            'stage_delays': list(stage_delays),
        })
    return render(request, 'dashboard/home.html', context)
