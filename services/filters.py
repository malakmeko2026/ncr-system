from django.db.models import Q
from apps.workflow.models import WorkflowStage, StagePermission


def _filter_ncrs_by_stage_role(ncrs_qs, user):
    if user.is_staff or not user.role:
        if hasattr(ncrs_qs, 'all'):
            return ncrs_qs.all()
        return ncrs_qs
    visible_stages = StagePermission.objects.filter(
        role=user.role, can_view=True
    ).values_list('stage__order', flat=True)
    return ncrs_qs.filter(current_stage_order__in=list(visible_stages))


def user_can_complete_stage(user, stage):
    if user.is_staff:
        return True
    if not user.role:
        return False
    return StagePermission.objects.filter(
        stage=stage, role=user.role, can_complete=True
    ).exists()


def user_can_assign_stage(user, stage):
    if user.is_staff:
        return True
    if not user.role:
        return False
    return StagePermission.objects.filter(
        stage=stage, role=user.role, can_assign=True
    ).exists()
