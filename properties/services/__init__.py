# properties/services/__init__.py

from .static_data import get_accommodation_type_name_map, get_property_type_category_map

# Warm the caches once at import time (module load), so the first
# record processed doesn't pay the disk-read cost.
get_accommodation_type_name_map()
get_property_type_category_map()