from rest_framework import viewsets, permissions, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import NCR, NCRStage, AuditLog
from .serializers import NCRSerializer, NCRStageSerializer, AuditLogSerializer


class NCRViewSet(viewsets.ModelViewSet):
    queryset = NCR.objects.select_related('engineer').prefetch_related('stages__stage').all()
    serializer_class = NCRSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'priority']
    search_fields = ['ncr_number', 'project_name', 'old_number', 'description']
    ordering_fields = ['created_at', 'priority', 'status']


class NCRStageViewSet(viewsets.ModelViewSet):
    queryset = NCRStage.objects.select_related('ncr', 'stage').all()
    serializer_class = NCRStageSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['performance', 'is_completed', 'ncr']


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related('user', 'ncr').all()
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['action', 'ncr']
