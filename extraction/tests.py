from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from .models import Connection, ExtractionJob, ExtractionResult

class ExtractionAPITests(APITestCase):

    # This function runs before every single test
    def setUp(self):
        """Set up the database with seed data for tests."""
        self.connection = Connection.objects.create(
            name="test-connection",
            api_token="test-token-123"
        )

        self.completed_job = ExtractionJob.objects.create(
            connection=self.connection,
            status='COMPLETED',
            total_records=2
        )

        ExtractionResult.objects.create(
            job=self.completed_job, 
            external_id="res-1", 
            data={"key": "value1"}
        )
        ExtractionResult.objects.create(
            job=self.completed_job, 
            external_id="res-2", 
            data={"key": "value2"}
        )

        self.pending_job = ExtractionJob.objects.create(
            connection=self.connection,
            status='PENDING'
        )

    def test_health_check(self):
        """Tests the /api/v1/health endpoint."""
        url = reverse('health_check') # We use the URL name
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "ok"})

    def test_list_jobs(self):
        """Tests the /api/v1/jobs/jobs endpoint."""
        url = reverse('jobs_list')
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # We created 2 jobs in setUp, so we expect 2 results
        self.assertEqual(response.data['count'], 2)

    def test_job_statistics(self):
        """Tests the /api/v1/jobs/statistics endpoint."""
        url = reverse('jobs_statistics')
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_jobs'], 2)
        self.assertEqual(response.data['total_records_extracted'], 2)
        self.assertEqual(response.data['jobs_by_status']['COMPLETED'], 1)

    def test_get_job_status_success(self):
        """Tests getting status for a valid job."""
        url = reverse('job_status', args=[self.pending_job.id])
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'PENDING')

    def test_get_job_results_success(self):
        """Tests getting results for a COMPLETED job."""
        url = reverse('job_results', args=[self.completed_job.id])
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Check for pagination 'results' key
        self.assertEqual(len(response.data), 2)

    def test_get_job_results_for_pending_job(self):
        """Tests that getting results for a PENDING job fails correctly."""
        url = reverse('job_results', args=[self.pending_job.id])
        response = self.client.get(url)

        # Should be a 400 Bad Request
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Job status is 'PENDING'. Results only available for 'COMPLETED' jobs.")

    def test_start_scan_synchronous(self):
        """Tests the POST /api/v1/scan/start endpoint (synchronous)."""
        url = reverse('scan_start')
        data = {
            "api_token": "new-token",
            "connection_name": "new-connection"
        }

        response = self.client.post(url, data, format='json')

        # Check that the response is 201 Created
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], "Job processing started (synchronously).")

        # Check that the job was actually created and COMPLETED
        job_id = response.data['job_id']
        job = ExtractionJob.objects.get(id=job_id)
        self.assertEqual(job.status, 'COMPLETED')
        self.assertEqual(job.total_records, 5) # From our task simulation
        self.assertEqual(job.connection.name, 'new-connection')