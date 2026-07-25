from rest_framework.routers import DefaultRouter
from .api_views import NCRViewSet, NCRStageViewSet, AuditLogViewSet

router = DefaultRouter()
router.register(r'ncr', NCRViewSet)
router.register(r'ncr-stages', NCRStageViewSet)
router.register(r'audit-logs', AuditLogViewSet)

urlpatterns = router.urls
