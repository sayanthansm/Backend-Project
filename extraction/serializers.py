from rest_framework import serializers
from .models import Connection, ExtractionJob, ExtractionResult

class ConnectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Connection
        fields = ['id', 'name', 'api_token', 'created_at']
        read_only_fields = ['id', 'created_at']

class ExtractionResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExtractionResult
        fields = ['id', 'external_id', 'data', 'extracted_at']

class JobSerializer(serializers.ModelSerializer):
    # This adds a nice 'connection_name' field instead of just the ID
    connection_name = serializers.CharField(source='connection.name', read_only=True)

    class Meta:
        model = ExtractionJob
        fields = [
            'id', 'connection_name', 'status', 'start_time', 'end_time',
            'total_records', 'celery_task_id', 'error_message', 'created_at'
        ]
        # All fields are read-only when we *get* job status
        read_only_fields = fields 

class JobStartSerializer(serializers.Serializer):
    """
    Serializer used just for the POST /api/v1/scan/start endpoint.
    It validates the data the user sends *to* us.
    """
    api_token = serializers.CharField(max_length=255, help_text="API token for the external source.")
    connection_name = serializers.CharField(max_length=255, help_text="A name to identify the connection.")
    # You could add other fields here, like 'data_type', 'since_date', etc. 