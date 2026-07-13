import logging
from django.core.management.base import BaseCommand, CommandError
from properties.services.sync import sync_accommodation_details
from scheduler.models import SyncJob

logger = logging.getLogger("properties.sync")


class Command(BaseCommand):
    help = "Sync accommodation_details from Booking.com JSON feed for a given date (format: YYYYMMDD)"

    def add_arguments(self, parser):
        parser.add_argument("date", type=str, help="Date folder to process, e.g. 20260708")

    def handle(self, *args, **options):
        date_str = options["date"]

        job = SyncJob.objects.create(
            job_name="sync_booking_properties",
            date_param=date_str,
            status=SyncJob.Status.STARTING,
        )

        try:
            job.mark_processing()
            summary = sync_accommodation_details(date_str)
            job.mark_completed(
                created=summary["created"],
                updated=summary["updated"],
                errors=summary["errors"],
            )
            self.stdout.write(self.style.SUCCESS(f"Done: {summary}"))

        except Exception as e:
            job.mark_failed(str(e))
            logger.critical(f"sync_booking_properties crashed: {e}", exc_info=True)
            raise CommandError(f"Sync failed: {e}")