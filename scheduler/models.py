from django.db import models
from django.utils import timezone


class SyncJob(models.Model):
    """
    Tracks one execution of a data-sync command (e.g. one run of
    'sync_booking_properties' for one date). Gives us the
    starting -> processing -> completed lifecycle required by the spec.
    """

    class Status(models.TextChoices):
        STARTING = "starting", "Starting"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    job_name = models.CharField(max_length=100)          # e.g. 'sync_booking_properties'
    date_param = models.CharField(max_length=8, blank=True)  # e.g. '20260708'
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.STARTING)

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    total_records = models.IntegerField(default=0)
    created_count = models.IntegerField(default=0)
    updated_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)

    error_message = models.TextField(blank=True)  # top-level failure, if the whole job crashes

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.job_name} [{self.date_param}] - {self.status}"

    def mark_processing(self):
        self.status = self.Status.PROCESSING
        self.save(update_fields=["status"])

    def mark_completed(self, created, updated, errors, total=None):
        self.status = self.Status.COMPLETED
        self.created_count = created
        self.updated_count = updated
        self.error_count = errors
        self.total_records = total if total is not None else (created + updated + errors)
        self.finished_at = timezone.now()
        self.save(update_fields=[
            "status", "created_count", "updated_count",
            "error_count", "total_records", "finished_at",
        ])

    def mark_failed(self, error_message: str):
        self.status = self.Status.FAILED
        self.error_message = error_message
        self.finished_at = timezone.now()
        self.save(update_fields=["status", "error_message", "finished_at"])