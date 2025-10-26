from django.core.management.base import BaseCommand
from django.utils import timezone
from extraction.models import Connection, ExtractionJob, ExtractionResult

class Command(BaseCommand):
    help = 'Seeds the database with initial data for testing the API endpoints.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("--- Clearing existing data... ---"))
        
        # Clear all old data
        ExtractionResult.objects.all().delete()
        ExtractionJob.objects.all().delete()
        Connection.objects.all().delete()
        
        self.stdout.write("--- Starting data seeding... ---")

        # 1. Create a Connection
        test_conn, _ = Connection.objects.get_or_create(
            name="local-test",
            defaults={'api_token': "testtoken"}
        )
        self.stdout.write(self.style.SUCCESS(f"Created Connection: {test_conn.name}"))

        # 2. Create a PENDING job
        pending_job = ExtractionJob.objects.create(
            connection=test_conn,
            status='PENDING',
        )
        self.stdout.write(self.style.SUCCESS(f"Created PENDING Job: {pending_job.id}"))

        # 3. Create a COMPLETED job with results
        start_time = timezone.now() - timezone.timedelta(minutes=10)
        end_time = timezone.now() - timezone.timedelta(minutes=5)
        
        completed_job = ExtractionJob.objects.create(
            connection=test_conn,
            status='COMPLETED',
            start_time=start_time,
            end_time=end_time,
            total_records=3,
        )
        self.stdout.write(self.style.SUCCESS(f"Created COMPLETED Job: {completed_job.id}"))

        # Add results to the completed job
        results = [
            ExtractionResult(
                job=completed_job,
                external_id="deal-100",
                data={"name": "Test Deal 1", "amount": 5000},
                extracted_at=start_time + timezone.timedelta(seconds=10)
            ),
            ExtractionResult(
                job=completed_job,
                external_id="deal-101",
                data={"name": "Test Deal 2", "amount": 12000},
                extracted_at=start_time + timezone.timedelta(seconds=20)
            ),
            ExtractionResult(
                job=completed_job,
                external_id="deal-102",
                data={"name": "Test Deal 3", "amount": 800},
                extracted_at=start_time + timezone.timedelta(seconds=30)
            ),
        ]
        ExtractionResult.objects.bulk_create(results)
        self.stdout.write(self.style.SUCCESS(f"Created 3 results for COMPLETED Job."))

        # 4. Create a CANCELLED job
        cancelled_job = ExtractionJob.objects.create(
            connection=test_conn,
            status='CANCELLED',
        )
        self.stdout.write(self.style.SUCCESS(f"Created CANCELLED Job: {cancelled_job.id}"))
        
        # 5. Create a FAILED job
        failed_job = ExtractionJob.objects.create(
            connection=test_conn,
            status='FAILED',
            error_message="Simulated API failure."
        )
        self.stdout.write(self.style.SUCCESS(f"Created FAILED Job: {failed_job.id}"))

        self.stdout.write(self.style.SUCCESS("\n--- Data seeding complete. ---"))