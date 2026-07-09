"""
Loads the static reference/lookup JSON files (`custom_static/`, `static/`)
into memory, once per process.

These files rarely change (they're not inside a dated folder), so there's
no reason to re-read them from disk on every property we process. We load
each one lazily on first use and cache it in memory for the rest of the
run.

This module does NOT touch the database — these lookups are used purely
to translate codes into human-readable names while processing a record
(e.g. accommodation_type `220` -> "Holiday homes").
"""

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings


def _data_dir() -> Path:
    return Path(settings.BOOKING_DATA_DIR)


def _load_json(relative_path: str) -> dict:
    """Read one JSON file relative to BOOKING_DATA_DIR. Returns {} if missing."""
    file_path = _data_dir() / relative_path
    if not file_path.exists():
        return {}
    with file_path.open(encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_hotel_types() -> dict:
    """accommodation_type integer ID -> name, e.g. {'220': 'Holiday homes'}."""
    return _load_json("custom_static/hotel_types.json")


@lru_cache(maxsize=1)
def get_property_type_categories() -> dict:
    """sub-type -> parent group, e.g. {'Aparthotels': 'Apartment'}."""
    return _load_json("static/property_type_categories.json")


@lru_cache(maxsize=1)
def get_amenity_map() -> dict:
    """raw amenity phrase -> master category, e.g. {'elevator': 'Accessibility'}."""
    return _load_json("static/amenity_map.json")


@lru_cache(maxsize=1)
def get_chain_and_brand() -> dict:
    """brand ID -> chain name, e.g. {'marriott_id': 'Marriott'}."""
    return _load_json("static/chain_and_brand.json")


@lru_cache(maxsize=1)
def get_constants() -> dict:
    """Multi-lingual translations for UI constants/facility names."""
    return _load_json("static/constants.json")


@lru_cache(maxsize=None)
def get_location_mapping(country_code: str, location_type: str) -> dict:
    """
    Resolve negative location IDs to names for one country.

    location_type is one of: 'city', 'district', 'landmark', 'region'.
    Example: get_location_mapping('bz', 'city') -> {'-1397214': 'Xixerella'}
    """
    country_code = country_code.lower()
    return _load_json(f"static/location_mapping/{country_code}/{location_type}.json")

@lru_cache(maxsize=1)
def get_meal_translations() -> dict:
    """Multi-lingual translations for meal plan names (e.g. breakfast, half-board)."""
    return _load_json("custom_static/meal_translations.json")


@lru_cache(maxsize=1)
def get_accommodation_type_name_map() -> dict:
    """
    Normalized: accommodation_type code -> en-us display name.
    Built from constants.json's {wrapper_key: {code: {name: {lang: ...}}}} shape.
    e.g. {'220': 'Vacation Home'}
    """
    raw = get_constants()
    accommodation_types = raw.get("accommodation_types", {})   # <- confirm this key name
    return {
        code: entry.get("name", {}).get("en-us", "")
        for code, entry in accommodation_types.items()
        if entry.get("name", {}).get("en-us")
    }


@lru_cache(maxsize=1)
def get_property_type_category_map() -> dict:
    """
    Normalized: property_type_name -> group_name.
    Built once from property_type_categories.json's list-of-dicts shape.
    e.g. {'Vacation Home': 'House'}
    """
    return {
        row["property_type_name"]: row.get("group_name", "")
        for row in get_property_type_categories()
        if row.get("property_type_name")
    }

def clear_cache():
    """
    Call this if the static files are updated and the app is still running
    (e.g. in a long-lived scheduler process) and you need fresh data
    without restarting.
    """
    get_hotel_types.cache_clear()
    get_property_type_categories.cache_clear()
    get_amenity_map.cache_clear()
    get_chain_and_brand.cache_clear()
    get_constants.cache_clear()
    get_location_mapping.cache_clear()
    get_meal_translations.cache_clear()
    get_accommodation_type_name_map.cache_clear()
    get_property_type_category_map.cache_clear() 