"""
Orchestrates the full pipeline for one date:
  1. Get changed + newly opened property IDs from the changelog
  2. Build the search feed lookup (currency, price, free_cancellation)
  3. Read accommodation_details records, filter by changelog IDs,
     process each, and merge-update in DB (missing fields keep old value)

This is the only place that touches the database.
"""

import logging
from .file_locator import (
    iter_all_accommodation_details,
    build_search_price_map,
    get_changelog_ids,
)
from .processor import process_rental_property
from properties.models import RentalProperty

logger = logging.getLogger("properties.sync")


def sync_accommodation_details(date_str: str) -> dict:
    logger.info(f"Starting sync for date={date_str}")

    changed_ids = set(get_changelog_ids(date_str, kind="changed"))
    opened_ids = set(get_changelog_ids(date_str, kind="opened"))
    relevant_ids = changed_ids | opened_ids

    if not relevant_ids:
        logger.info(f"No changelog IDs found for date={date_str}; nothing to sync.")
        return {"date": date_str, "created": 0, "updated": 0, "errors": 0, "skipped": 0}

    search_price_map = build_search_price_map(date_str)
    created_count = updated_count = error_count = skipped_count = 0

    for raw in iter_all_accommodation_details(date_str):
        raw_id = raw.get("id")

        # Only touch properties the changelog says actually changed/opened today
        if raw_id not in relevant_ids:
            skipped_count += 1
            continue

        try:
            processed = process_rental_property(raw, search_price_map)
            feed_provider_id = processed.pop("feed_provider_id")

            existing = RentalProperty.objects.filter(feed_provider_id=feed_provider_id).first()

            if existing:
                # Only overwrite fields that have a real, non-empty new value;
                # anything missing/None in this run keeps its existing DB value.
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
            logger.error(f"Failed to process property (raw id={raw_id}): {e}", exc_info=True)
            continue

    summary = {
        "date": date_str,
        "created": created_count,
        "updated": updated_count,
        "errors": error_count,
        "skipped": skipped_count,
    }
    logger.info(f"Finished sync for date={date_str}: {summary}")
    return summary