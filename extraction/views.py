from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, OpenApiParameter, inline_serializer
from rest_framework import serializers

from .models import Connection, ExtractionJob, ExtractionResult
from .serializers import JobSerializer, ExtractionResultSerializer, JobStartSerializer
from .tasks import run_extraction_job  # We import our function

# --- SCAN ENDPOINTS ---

class StartScanView(APIView):
    """
    Starts a new data extraction job.
    Creates a Connection record if one does not exist for the given token/name.
    """
    @extend_schema(
        request=JobStartSerializer,
        responses={
            201: inline_serializer(
                'JobStartResponse',
                fields={'job_id': serializers.UUIDField(), 'status': serializers.CharField()}
            ),
            400: None
        }
    )
    def post(self, request):
        serializer = JobStartSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        api_token = serializer.validated_data['api_token']
        connection_name = serializer.validated_data['connection_name']

        # 1. Get or create Connection
        connection, _ = Connection.objects.get_or_create(
            name=connection_name,
            defaults={'api_token': api_token}
        )

        # 2. Create the Job
        job = ExtractionJob.objects.create(
            connection=connection,
            status='PENDING',
        )

        # --- MODIFICATION: Run the job synchronously ---
        # This will block the request until the function is done
        run_extraction_job(job.id)

        # Return the '201 Created' response after the job is finished
        return Response(
            {"job_id": job.id, "status": "Job processing started (synchronously)."},
            status=status.HTTP_201_CREATED
        )

@api_view(['GET'])
@extend_schema(
    parameters=[OpenApiParameter(name='job_id', type=str, location=OpenApiParameter.PATH)],
    responses={200: JobSerializer, 404: None}
)
def job_status_view(request, job_id):
    """
    Retrieves the current status of a specific extraction job.
    """
    try:
        job = ExtractionJob.objects.get(id=job_id)
        serializer = JobSerializer(job)
        return Response(serializer.data)
    except ExtractionJob.DoesNotExist:
        return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

class JobResultsListView(ListAPIView):
    """
    Retrieves the paginated results for a completed extraction job.
    """
    serializer_class = ExtractionResultSerializer
    pagination_class = None # Use default pagination set in settings.py

    @extend_schema(
        parameters=[OpenApiParameter(name='job_id', type=str, location=OpenApiParameter.PATH)],
        responses={200: ExtractionResultSerializer(many=True), 404: None, 400: None}
    )
    def get_queryset(self):
        job_id = self.kwargs['job_id']
        try:
            # Only return results for the specified job
            job = ExtractionJob.objects.get(id=job_id)
            return ExtractionResult.objects.filter(job=job).order_by('extracted_at')
        except ExtractionJob.DoesNotExist:
            return ExtractionResult.objects.none()

    def list(self, request, *args, **kwargs):
        # We add this check to provide a cleaner error message
        job_id = self.kwargs['job_id']
        try:
            job = ExtractionJob.objects.get(id=job_id)
        except ExtractionJob.DoesNotExist:
            return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

        if job.status != 'COMPLETED':
            return Response(
                {"detail": f"Job status is '{job.status}'. Results only available for 'COMPLETED' jobs."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # If job exists and is completed, proceed with the default ListAPIView logic
        return super().list(request, *args, **kwargs)


@api_view(['POST'])
@extend_schema(
    parameters=[OpenApiParameter(name='job_id', type=str, location=OpenApiParameter.PATH)],
    responses={200: None, 404: None, 400: None}
)
def cancel_job_view(request, job_id):
    """
    Attempts to cancel a PENDING or IN_PROGRESS job.
    (Note: With our current sync task, a job is never 'IN_PROGRESS' for long)
    """
    try:
        job = ExtractionJob.objects.get(id=job_id)
    except ExtractionJob.DoesNotExist:
        return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

    if job.status in ['COMPLETED', 'FAILED', 'CANCELLED']:
        return Response({"detail": f"Job is already in final state: {job.status}"}, status=status.HTTP_400_BAD_REQUEST)

    job.status = 'CANCELLED'
    job.end_time = timezone.now()
    job.save()

    return Response({"detail": f"Job {job_id} successfully cancelled."}, status=status.HTTP_200_OK)


@api_view(['DELETE'])
@extend_schema(
    parameters=[OpenApiParameter(name='job_id', type=str, location=OpenApiParameter.PATH)],
    responses={204: None, 404: None}
)
def remove_job_view(request, job_id):
    """
    Deletes the job and all associated ExtractionResult data.
    """
    try:
        job = ExtractionJob.objects.get(id=job_id)
        job.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    except ExtractionJob.DoesNotExist:
        return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)


# --- JOBS ENDPOINTS ---

class JobsListAPIView(ListAPIView):
    """
    Lists all extraction jobs with optional filtering by status.
    """
    queryset = ExtractionJob.objects.all().order_by('-created_at')
    serializer_class = JobSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(name='status', type=str, description='Filter by job status (e.g., COMPLETED)'),
        ]
    )
    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get('status')

        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)
        
        return queryset


@api_view(['GET'])
@extend_schema(
    responses={
        200: inline_serializer(
            'JobStatsResponse',
            fields={
                'total_jobs': serializers.IntegerField(),
                'jobs_by_status': serializers.DictField(),
                'total_records_extracted': serializers.IntegerField(),
            }
        )
    }
)
def job_statistics_view(request):
    """
    Provides basic statistics about all extraction jobs.
    """
    jobs_count = ExtractionJob.objects.count()
    # NEW, FIXED LINES:
    status_counts = ExtractionJob.objects.values('status').annotate(count=Count('status'))
    jobs_by_status = {item['status']: item['count'] for item in status_counts}
    total_records = ExtractionJob.objects.filter(status='COMPLETED').aggregate(Sum('total_records'))['total_records__sum'] or 0

    stats = {
        "total_jobs": jobs_count,
        "jobs_by_status": jobs_by_status,
        "total_records_extracted": total_records,
    }

    return Response(stats)


# --- HEALTH ENDPOINT ---

@api_view(['GET'])
@extend_schema(responses={200: inline_serializer('HealthCheck', fields={'status': serializers.CharField()})})
def health_view(request):
    """
    Basic health check endpoint.
    """
    return Response({"status": "ok"})