"""
The single processing function :

    "one function that goes through all the fields, processes them,
    and returns everything at once at the end."

`process_rental_property(raw)`:
  - Input:  one raw `rental_property` dict (already loaded from disk by
            file_locator.py)
  - Output: one plain dict, fully cleaned/typed, with keys matching
            RentalProperty's field names exactly — so the caller can do:
                RentalProperty.objects.update_or_create(
                    external_id=result["external_id"], defaults=result
                )
  - Pure function: no database access, no I/O, no side effects. Same
    input always produces the same output, so it's trivial to unit-test.
"""

from curses import raw
import re
from datetime import datetime
from django.utils.text import slugify

from .static_data import get_accommodation_type_name_map, get_property_type_category_map


def resolve_property_type(accommodation_type_code) -> tuple[str, str]:
    """
    220 -> get_accommodation_type_name_map()['220'] -> 'Vacation Home'
        -> get_property_type_category_map()['Vacation Home'] -> 'House'
    """
    if accommodation_type_code is None:
        return "", ""

    en_us_name = get_accommodation_type_name_map().get(str(accommodation_type_code), "")
    if not en_us_name:
        return "", ""

    group_name = get_property_type_category_map().get(en_us_name, "")
    return en_us_name, group_name


_LATLON_PATTERN = re.compile(r"POINT \(([-\d.]+) ([-\d.]+)\)")


def _parse_latlon(raw_latlon: str | None) -> tuple[float | None, float | None]:
    """
    Source gives coordinates as a WKT-style string:
        "SRID=4326;POINT (-88.001641 17.882912)"
    which is (longitude latitude), in that order. Returns (latitude, longitude)
    or (None, None) if the string is missing or doesn't match.
    """
    if not raw_latlon:
        return None, None
    match = _LATLON_PATTERN.search(raw_latlon)
    if not match:
        return None, None
    longitude, latitude = match.group(1), match.group(2)
    return float(latitude), float(longitude)


def _parse_datetime(value: str | None):
    """Source timestamps are ISO 8601 with a UTC offset, e.g. '2026-07-08T00:01:02.265305-07:00'."""
    if not value:
        return None
    return datetime.fromisoformat(value)


def _to_decimal_safe(value, default=None):
    """Source sometimes sends numbers as strings (e.g. review_score_general: '0.00')."""
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

property_type, property_type_category = resolve_property_type(raw.get("accommodation_type"))

def process_rental_property(raw: dict) -> dict:
    """Transform one raw rental_property dict into a clean dict for RentalProperty."""

    latitude, longitude = _parse_latlon(raw.get("latlon"))

    result = {
        # --- Identity -----------------------------------------------------
        "external_id": f"BC-{(raw.get('id') or '').strip()}",
        "feed": 11,
        "feed_provider_id": (str(raw.get("id") or "").strip()),
        "feed_provider_id": (raw.get("url", {}).get("app") or raw.get("url", {}).get("web")or "").strip(),

        # --- Basic info -----------------------------------------------------
        "property_name": (raw.get("name", {}).get("en-us") or "").strip(),
        "property_slug": slugify((raw.get("name", {}).get("en-us") or "").strip()),
        "property_type": property_type,
        "property_type_category": property_type_category,

        # --- Location -----------------------------------------------------
        "city": raw.get("city") or "",
        "country": raw.get("country") or "",
        "country_code": raw.get("country_code") or "",
        "location_display": raw.get("display") or "",
        "partner_location_id": raw.get("partner_location_id") or "",
        "latitude": latitude,
        "longitude": longitude,

        # --- Ratings & size -----------------------------------------------
        "star_rating": raw.get("star_rating"),
        "review_score": _to_decimal_safe(raw.get("review_score")),
        "review_score_general": _to_decimal_safe(raw.get("review_score_general")),
        "number_of_review": raw.get("number_of_review") or 0,
        "bedroom_count": raw.get("bedroom_count"),
        "bathroom_count": raw.get("bathroom_count"),
        "occupancy": raw.get("occupancy"),
        "max_occupancy": raw.get("max_occupancy"),

        # --- Pricing & stay rules -----------------------------------------------
        "currency": raw.get("currency") or "USD",
        "price": _to_decimal_safe(raw.get("usd_price")),
        "min_stay": raw.get("min_stay") or 1,

        # --- Media -----------------------------------------------------
        "feature_image": raw.get("feature_image") or "",
        "images": raw.get("images") or [],

        # --- Nested source data, stored as-is -----------------------------------------------
        "amenities": raw.get("amenities") or [],
        "amenity_categories": raw.get("amenity_categories") or [],
        "policy": raw.get("policy") or {},
        "distances": raw.get("distances") or {},
        "property_flags": raw.get("property_flags") or {},

        # --- Status -----------------------------------------------------
        "is_published": bool(raw.get("published", True)),

        # --- Source timestamps -----------------------------------------------
        "source_created_at": _parse_datetime(raw.get("created_at")),
        "source_updated_at": _parse_datetime(raw.get("updated_at")),

        # --- Safety net: keep the full original record -----------------------------------------------
        "raw_data": raw,
    }

    return result