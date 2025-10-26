from django.urls import path
from .views import (
    health_view, StartScanView, job_status_view, JobResultsListView,
    cancel_job_view, remove_job_view, JobsListAPIView, job_statistics_view
)

urlpatterns = [
    # Health Check
    path('health', health_view, name='health_check'),

    # Scan Endpoints
    path('scan/start', StartScanView.as_view(), name='scan_start'),
    path('scan/status/<uuid:job_id>', job_status_view, name='job_status'),
    path('scan/result/<uuid:job_id>', JobResultsListView.as_view(), name='job_results'),
    path('scan/cancel/<uuid:job_id>', cancel_job_view, name='job_cancel'),
    path('scan/remove/<uuid:job_id>', remove_job_view, name='job_remove'),

    # Jobs Endpoints
    path('jobs/jobs', JobsListAPIView.as_view(), name='jobs_list'),
    path('jobs/statistics', job_statistics_view, name='jobs_statistics'),
]