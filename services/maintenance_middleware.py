from django.shortcuts import render
from django.conf import settings
from apps.settings.models import SystemSetting


class MaintenanceModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(settings.STATIC_URL) or request.path.startswith('/media/'):
            return self.get_response(request)

        maintenance = SystemSetting.get('maintenance_mode', '0')
        if maintenance == '1':
            if not request.user.is_authenticated or not request.user.is_staff:
                allowed_paths = ['/accounts/login/', '/i18n/']
                if not any(request.path.startswith(p) for p in allowed_paths):
                    return render(request, 'maintenance.html', status=503)
        return self.get_response(request)
