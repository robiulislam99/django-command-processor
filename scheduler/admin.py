from django.contrib import admin
from .models import SyncJob, ScheduleConfig


@admin.register(SyncJob)
class SyncJobAdmin(admin.ModelAdmin):
    list_display = ("job_name", "date_param", "status", "started_at", "finished_at", "created_count", "updated_count", "error_count")
    list_filter = ("status", "job_name")
    readonly_fields = [f.name for f in SyncJob._meta.fields]


@admin.register(ScheduleConfig)
class ScheduleConfigAdmin(admin.ModelAdmin):
    list_display = ("command_name", "frequency", "run_time", "weekday", "day_of_month", "status", "is_active", "last_triggered_at")
    list_filter = ("frequency", "is_active", "status")