"""
Finds and reads files from the dated Booking.com feed folders:

    booking/
      changelog/<date>/booking_changed_<date>.json
      accommodation_details/<date>/changed/booking_details_<date>_changed_<i>.json
      accommodation_details/<date>/opened/booking_details_<date>_opened_<i>.json
      reviews/<date>/...
      reviews_scores/<date>/...
      search/<date>/...

`<date>` is always an 8-digit string, e.g. "20260708".

This module only reads files — it never touches the database, and it
knows nothing about what a "processed property" looks like. That keeps
it reusable for every feed type (accommodation_details, reviews,
reviews_scores, search) since they all share the same
date/changed-or-opened layout.
"""

import json
from datetime import date as date_type
from pathlib import Path
from typing import Iterator, Literal

from django.conf import settings

FeedName = Literal["accommodation_details", "reviews", "reviews_scores", "search"]
Bucket = Literal["changed", "opened"]


def _data_dir() -> Path:
    return Path(settings.BOOKING_DATA_DIR)


def format_date(d: date_type) -> str:
    """Convert a date object to the folder-name format, e.g. 2026-07-08 -> '20260708'."""
    return d.strftime("%Y%m%d")


def get_changelog_ids(date_str: str, kind: Literal["changed", "opened", "closed"] = "changed") -> list:
    """
    Read changelog/<date>/booking_<kind>_<date>.json — a flat list of
    property IDs. `kind` is one of:
      - 'changed': properties updated that day (existing behavior)
      - 'opened':  properties newly added/listed that day
      - 'closed':  properties removed/delisted that day

    Returns [] if the file doesn't exist yet for that date/kind.
    """
    file_path = _data_dir() / "changelog" / date_str / f"booking_{kind}_{date_str}.json"
    if not file_path.exists():
        return []
    with file_path.open(encoding="utf-8") as f:
        return json.load(f)


# Kept as a thin wrapper for backwards compatibility with existing calls
# and tests — get_changed_property_ids(date) is just get_changelog_ids(date, 'changed').
def get_changed_property_ids(date_str: str) -> list:
    return get_changelog_ids(date_str, "changed")


def list_feed_files(feed: FeedName, date_str: str, bucket: Bucket) -> list[Path]:
    """
    List every JSON file for a given feed/date/bucket, e.g.:
    list_feed_files('accommodation_details', '20260708', 'changed')
    -> [.../booking_details_20260708_changed_0.json, ..._1.json, ...]

    Returns [] if the folder doesn't exist (feed not yet delivered for
    that date, or that bucket is empty).
    """
    folder = _data_dir() / feed / date_str / bucket
    if not folder.exists():
        return []
    return sorted(folder.glob("*.json"))


def read_feed_records(feed: FeedName, date_str: str, bucket: Bucket) -> Iterator[dict]:
    """
    Read every JSON file for a feed/date/bucket and yield each record's
    inner `rental_property` (or file's raw top-level dict, if it doesn't
    use that wrapper — e.g. reviews/search files have a different shape).

    This yields one dict per file for now; if a single file ever contains
    a list of many records instead of one, this is the place to change
    that, without touching any code that calls it.
    """
    for file_path in list_feed_files(feed, date_str, bucket):
        with file_path.open(encoding="utf-8") as f:
            data = json.load(f)
        # accommodation_details files wrap the record in "rental_property";
        # other feeds may not — handle both without guessing wrong.
        yield data.get("rental_property", data)


def build_search_price_map(date_str: str) -> dict:
    """
    Reads every search feed file for a date (both 'changed' and 'opened'
    buckets) and builds a lookup: property id -> {currency, price}.

    Search records look like:
    {
      "id": 16124699,
      "currency": {"accommodation": "EUR", "booker": "USD"},
      "price": {"base": {"accommodation_currency": 107.14, "booker_currency": 122.5}},
      ...
    }

    Call this ONCE per date, before processing accommodation_details records,
    then look up each property by raw.get("id") in the returned dict.
    """
    price_map = {}
    for bucket in ("changed", "opened"):
        for record in read_feed_records("search", date_str, bucket):
            record_id = record.get("id")
            if record_id is None:
                continue
            price_map[record_id] = {
                "currency": record.get("currency", {}).get("booker"),
                "price": record.get("price", {}).get("base", {}).get("booker_currency"),
            }
    return price_map


def iter_all_accommodation_details(date_str: str) -> Iterator[dict]:
    """
    Convenience: yields every accommodation_details record for a date,
    across both the 'changed' and 'opened' buckets.
    """
    for bucket in ("changed", "opened"):
        yield from read_feed_records("accommodation_details", date_str, bucket)