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


class ScheduleConfig(models.Model):
    """
    Defines WHEN a command should run automatically.
    A single active config per frequency type is typical, but this
    allows multiple, e.g. different commands on different schedules.
    """

    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    command_name = models.CharField(max_length=100, default="sync_booking_properties")
    frequency = models.CharField(max_length=10, choices=Frequency.choices)

    run_time = models.TimeField(help_text="Time of day to run, e.g. 02:00")
    weekday = models.IntegerField(choices=Weekday.choices, null=True, blank=True, help_text="Required for weekly")
    day_of_month = models.IntegerField(null=True, blank=True, help_text="Required for monthly (1-28 recommended)")

    is_active = models.BooleanField(default=True)
    last_triggered_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.command_name} ({self.frequency} @ {self.run_time})"