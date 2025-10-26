from django.db import models
from django.utils import timezone
import uuid

class Connection(models.Model):
    """
    Represents a connection or source from which data will be extracted.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    api_token = models.CharField(max_length=255, help_text="Token for the external API (e.g., HubSpot)")
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name

class ExtractionJob(models.Model):
    """
    Represents a single job to extract data from a Connection.
    """
    JOB_STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connection = models.ForeignKey(Connection, on_delete=models.PROTECT, related_name='jobs')
    status = models.CharField(max_length=20, choices=JOB_STATUS_CHOICES, default='PENDING')
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    total_records = models.IntegerField(default=0)
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Job {self.id} - {self.status}"

class ExtractionResult(models.Model):
    """
    Stores individual extracted records associated with a job.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(ExtractionJob, on_delete=models.CASCADE, related_name='results')
    external_id = models.CharField(max_length=255, db_index=True, help_text="ID of the record in the external system")
    data = models.JSONField()
    extracted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        # Prevents duplicates for the same external_id within the same job
        unique_together = ('job', 'external_id')

    def __str__(self):
        return f"Result {self.external_id} for Job {self.job.id}"