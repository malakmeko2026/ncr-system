from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _
from apps.ncr.models import NCRStage, NCR


@shared_task
def check_delayed_stages():
    now = timezone.now()
    overdue_stages = NCRStage.objects.filter(
        is_completed=False,
        start_date__isnull=False,
    ).select_related('ncr', 'stage', 'assigned_to')

    for stage in overdue_stages:
        expected_end = stage.start_date + timezone.timedelta(days=stage.stage.planned_days)
        if now <= expected_end:
            continue
        delay_days = (now - expected_end).days
        subject = _('NCR Delayed Alert - %(number)s') % {'number': stage.ncr.ncr_number}
        message = (
            _('NCR: %(number)s') % {'number': stage.ncr.ncr_number} + '\n'
            + _('Stage: %(name)s') % {'name': stage.stage.name} + '\n'
            + _('Delay: %(days)d days') % {'days': delay_days} + '\n'
            + _('Project: %(project)s') % {'project': stage.ncr.project_name}
        )
        if stage.assigned_to and stage.assigned_to.email:
            send_mail(
                subject, message,
                settings.DEFAULT_FROM_EMAIL,
                [stage.assigned_to.email],
                fail_silently=True,
            )


@shared_task
def send_ncr_notification(ncr_id, subject, message, recipient_list):
    send_mail(
        subject, message,
        settings.DEFAULT_FROM_EMAIL,
        recipient_list,
        fail_silently=True,
    )
