from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError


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
    Defines WHEN a command should run automatically, and mirrors the
    lifecycle status of its most recent triggered run
    (starting -> processing -> completed / failed).
    status stays NULL until this schedule has been triggered at least once.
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

    class Status(models.TextChoices):
        STARTING = "starting", "Starting"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    command_name = models.CharField(max_length=100, default="sync_booking_properties")
    frequency = models.CharField(max_length=10, choices=Frequency.choices)

    run_time = models.TimeField(help_text="Time of day to run, e.g. 02:00")
    weekday = models.IntegerField(choices=Weekday.choices, null=True, blank=True, help_text="Required for weekly")
    day_of_month = models.IntegerField(null=True, blank=True, help_text="Required for monthly (1-28 recommended)")

    is_active = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, null=True, blank=True,
        help_text="Lifecycle status of the most recent triggered run. Null until first triggered.",
    )
    last_triggered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-run_time"]

    def __str__(self):
        return f"{self.command_name} ({self.frequency} @ {self.run_time})"

    def clean(self):
        """
        Enforce that each frequency type has exactly the fields it needs:
          - daily:   run_time only
          - weekly:  run_time + weekday
          - monthly: run_time + day_of_month
        """
        errors = {}

        if not self.run_time:
            errors["run_time"] = "run_time is required for every schedule."

        if self.frequency == self.Frequency.DAILY:
            if self.weekday is not None:
                errors["weekday"] = "weekday must not be set for a daily schedule."
            if self.day_of_month is not None:
                errors["day_of_month"] = "day_of_month must not be set for a daily schedule."

        elif self.frequency == self.Frequency.WEEKLY:
            if self.weekday is None:
                errors["weekday"] = "weekday is required for a weekly schedule."
            if self.day_of_month is not None:
                errors["day_of_month"] = "day_of_month must not be set for a weekly schedule."

        elif self.frequency == self.Frequency.MONTHLY:
            if self.day_of_month is None:
                errors["day_of_month"] = "day_of_month is required for a monthly schedule."
            elif not (1 <= self.day_of_month <= 28):
                errors["day_of_month"] = "day_of_month must be between 1 and 28 (to stay valid across all months)."
            if self.weekday is not None:
                errors["weekday"] = "weekday must not be set for a monthly schedule."

        else:
            errors["frequency"] = f"Unknown frequency: {self.frequency}"

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()   # ensures clean() always runs, even outside forms/admin
        super().save(*args, **kwargs)

    def mark_starting(self):
        self.status = self.Status.STARTING
        self.save(update_fields=["status"])

    def mark_processing(self):
        self.status = self.Status.PROCESSING
        self.save(update_fields=["status"])

    def mark_completed(self):
        self.status = self.Status.COMPLETED
        self.save(update_fields=["status"])

    def mark_failed(self):
        self.status = self.Status.FAILED
        self.save(update_fields=["status"])