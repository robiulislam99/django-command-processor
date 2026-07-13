"""
Orchestrates the full pipeline for one date:
  1. Get changed + newly opened property IDs from the changelog
  2. Build the search feed lookup (currency, price, free_cancellation)
  3. Read every accommodation_details record, process it, save/update in DB

This is the only place that touches the database.
"""

import logging
from .file_locator import iter_all_accommodation_details, build_search_price_map
from .processor import process_rental_property
from properties.models import RentalProperty

logger = logging.getLogger("properties.sync")


def sync_accommodation_details(date_str: str) -> dict:
    logger.info(f"Starting sync for date={date_str}")
    search_price_map = build_search_price_map(date_str)
    created_count = updated_count = error_count = 0

    for raw in iter_all_accommodation_details(date_str):
        try:
            processed = process_rental_property(raw, search_price_map)
            feed_provider_id = processed.pop("feed_provider_id")

            existing = RentalProperty.objects.filter(feed_provider_id=feed_provider_id).first()

            if existing:
                for field, new_value in processed.items():
                    if new_value not in (None, "", [], {}):
                        setattr(existing, field, new_value)
                existing.save()
                updated_count += 1
            else:
                RentalProperty.objects.create(feed_provider_id=feed_provider_id, **processed)
                created_count += 1

        except Exception as e:
            error_count += 1
            logger.error(f"Failed to process property (raw id={raw.get('id')}): {e}", exc_info=True)
            continue

    summary = {"date": date_str, "created": created_count, "updated": updated_count, "errors": error_count}
    logger.info(f"Finished sync for date={date_str}: {summary}")
    return summary