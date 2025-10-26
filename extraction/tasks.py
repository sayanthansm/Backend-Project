from django.utils import timezone
from .models import ExtractionJob, ExtractionResult
import time


def run_extraction_job(job_id):
    """
    This is the main function that does the extraction work.
    It will run SYNCHRONOUSLY (blocking the API request).
    """
    try:
        job = ExtractionJob.objects.get(id=job_id)
        job.status = 'IN_PROGRESS'
        job.start_time = timezone.now()
        job.save()

        # --- Simulate real work ---
        print(f"--- [SYNC] Starting extraction for Job {job_id} ---")

        # Simulate an API call delay
        time.sleep(3) 

        # Simulate creating 5 records
        records_to_create = []
        total_records = 5
        for i in range(total_records):
            records_to_create.append(
                ExtractionResult(
                    job=job,
                    external_id=f"ext_id_{job_id.hex[:4]}_{i}",
                    data={"field1": f"value{i}", "deal_amount": 1000 + i * 10}
                )
            )

        ExtractionResult.objects.bulk_create(records_to_create)
        print(f"--- [SYNC] Completed extraction for Job {job_id}. {total_records} records saved. ---")
        # --- End simulation ---

        # Mark job as completed
        job.status = 'COMPLETED'
        job.end_time = timezone.now()
        job.total_records = total_records
        job.save()

    except ExtractionJob.DoesNotExist:
        print(f"[SYNC] Job {job_id} not found.")
    except Exception as e:
        # Catch any failure during the process
        print(f"[SYNC] Job {job_id} failed with error: {e}")
        job = ExtractionJob.objects.get(id=job_id) # Re-fetch job
        job.status = 'FAILED'
        job.end_time = timezone.now()
        job.error_message = str(e)
        job.save()