from rest_framework import serializers
from .models import NCR, NCRStage, AuditLog


class NCRStageSerializer(serializers.ModelSerializer):
    stage_name = serializers.CharField(source='stage.name', read_only=True)
    stage_planned_days = serializers.IntegerField(source='stage.planned_days', read_only=True)

    class Meta:
        model = NCRStage
        fields = '__all__'


class NCRSerializer(serializers.ModelSerializer):
    stages = NCRStageSerializer(many=True, read_only=True)
    engineer_name = serializers.CharField(source='engineer.name', read_only=True, default=None)

    class Meta:
        model = NCR
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at', 'closed_at')


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = AuditLog
        fields = '__all__'
