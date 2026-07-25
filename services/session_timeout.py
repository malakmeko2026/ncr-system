from django.utils import timezone
from django.contrib.auth import logout
from django.shortcuts import redirect
from apps.settings.models import SystemSetting


class SessionTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            timeout_str = SystemSetting.get('session_timeout_minutes', '0')
            try:
                timeout_minutes = int(timeout_str)
            except (ValueError, TypeError):
                timeout_minutes = 0
            if timeout_minutes > 0:
                last_activity = request.session.get('last_activity')
                now = timezone.now()
                if last_activity:
                    last = timezone.datetime.fromisoformat(last_activity)
                    if (now - last).total_seconds() > timeout_minutes * 60:
                        logout(request)
                        return redirect('accounts:login')
                request.session['last_activity'] = now.isoformat()
        return self.get_response(request)
