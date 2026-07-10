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
from .static_data import resolve_country_name, resolve_city_name
from django.contrib.gis.geos import Point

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


def resolve_latlon(raw_latitude, raw_longitude):
    """
    raw lat/lon (float or str) -> GEOS Point with SRID 4326,
    ready to assign directly to a PointField (geography=True).
    Point() takes (x, y) = (longitude, latitude) — order matters!
    """
    if raw_latitude is None or raw_longitude is None:
        return None
    try:
        lat = float(raw_latitude)
        lon = float(raw_longitude)
    except (TypeError, ValueError):
        return None
    return Point(lon, lat, srid=4326)   # x=longitude, y=latitude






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
country_code = raw.get("country") or ""
coordinates = raw.get("coordinates", {})
rating = raw.get("rating", {})



def process_rental_property(raw: dict) -> dict:
    """Transform one raw rental_property dict into a clean dict for RentalProperty."""

    latitude, longitude = _parse_latlon(raw.get("latlon"))

    result = {
        # --- Identity -------------------------------------------from .static_data import resolve_country_name----------
        "external_id": f"BC-{(raw.get('id') or '').strip()}",
        "feed": 11,
        "feed_provider_id": (str(raw.get("id") or "").strip()),
        "feed_provider_url": (raw.get("url", {}).get("app") or raw.get("url", {}).get("web")or "").strip(),

        # --- Basic info -----------------------------------------------------
        "property_name": (raw.get("name", {}).get("en-us") or "").strip(),
        "property_slug": slugify((raw.get("name", {}).get("en-us") or "").strip()),
        "property_type": property_type,
        "property_type_category": property_type_category,

        # --- Location -----------------------------------------------------
        "city": resolve_city_name(country_code, raw.get("city")),
        "country": resolve_country_name(raw.get("country") or ""),
        "country_code": raw.get("country") or "",
        "location_display": (raw.get("location", {}).get("address", {}).get("en-us") or "").strip(),
        "partner_location_id": raw.get("city") or "",
        "latlon": resolve_latlon(coordinates.get("latitude"), coordinates.get("longitude")),

        # --- Ratings & size -----------------------------------------------
        "star_rating": rating.get("stars"),
        "review_score": rating.get("review_score"),
        "review_score_general": _to_decimal_safe(raw.get("review_score_general")),
        "number_of_review": rating.get("number_of_reviews") or 0,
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