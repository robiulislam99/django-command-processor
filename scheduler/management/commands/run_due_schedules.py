import logging
from datetime import datetime
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone
from scheduler.models import ScheduleConfig

logger = logging.getLogger("properties.sync")


class Command(BaseCommand):
    """
    Meant to run every minute via cron. Checks all active ScheduleConfig
    rows; if the current time matches, triggers the target command with
    today's date.

    Cron entry (host machine or inside container):
        * * * * * docker compose exec -T web python manage.py run_due_schedules
    """
    help = "Checks scheduled configs and triggers due sync commands."

    def handle(self, *args, **options):
        now = timezone.localtime()
        current_time = now.time().replace(second=0, microsecond=0)

        due_configs = ScheduleConfig.objects.filter(is_active=True)

        for config in due_configs:
            if self._is_due(config, now, current_time):
                self._trigger(config, now)

    def _is_due(self, config, now, current_time) -> bool:
        # avoid re-triggering twice in the same minute
        if config.last_triggered_at and config.last_triggered_at.replace(second=0, microsecond=0) == now.replace(second=0, microsecond=0):
            return False

        if config.run_time.replace(second=0, microsecond=0) != current_time:
            return False

        if config.frequency == ScheduleConfig.Frequency.DAILY:
            return True

        if config.frequency == ScheduleConfig.Frequency.WEEKLY:
            return config.weekday == now.weekday()

        if config.frequency == ScheduleConfig.Frequency.MONTHLY:
            return config.day_of_month == now.day

        return False


    def _trigger(self, config, now):
        date_str = now.strftime("%Y%m%d")
        logger.info(f"Triggering scheduled command: {config.command_name} for {date_str}")

        config.mark_starting()

        try:
            config.mark_processing()
            call_command(config.command_name, date_str)
            config.mark_completed()
        except Exception as e:
            config.mark_failed()
            logger.error(f"Scheduled command {config.command_name} failed: {e}", exc_info=True)
        finally:
            config.last_triggered_at = now
            config.save(update_fields=["last_triggered_at"])