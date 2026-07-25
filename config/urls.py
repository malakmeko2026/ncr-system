from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from services.error_handler import (
    custom_error_handler_404,
    custom_error_handler_500,
    custom_error_handler_403,
    custom_error_handler_400,
)

handler404 = 'services.error_handler.custom_error_handler_404'
handler500 = 'services.error_handler.custom_error_handler_500'
handler403 = 'services.error_handler.custom_error_handler_403'
handler400 = 'services.error_handler.custom_error_handler_400'

urlpatterns = [
    path('', lambda req: redirect('dashboard:home' if req.user.is_authenticated else 'accounts:login')),
    path('i18n/', include('django.conf.urls.i18n')),
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('ncr/', include('apps.ncr.urls')),
    path('workflow/', include('apps.workflow.urls')),
    path('dashboard/', include('apps.dashboard.urls')),
    path('reports/', include('apps.reports.urls')),
    path('settings/', include('apps.settings.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('api/', include('apps.ncr.api_urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
