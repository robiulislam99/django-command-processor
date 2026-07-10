"""
Models for the `properties` app.

Fields we actually
query/filter/sort on get real typed columns; anything nested or
dictionary-shaped in the source JSON (amenities, policy, distances,
property_flags, images) is stored as JSONField, matching the source
shape directly instead of being split into extra tables.
"""
from django.contrib.gis.db import models as gis_models
from django.db import models


class RentalProperty(models.Model):
    """
    One rental listing, built directly from the finalized Booking.com
    `rental_property` JSON shape.
    """

    # --- Identity -----------------------------------------------------
    external_id = models.CharField(
        max_length=64,
        primary_key=True,
        db_index=True,
        help_text="Source `id`, e.g. 'BC-10178627'.",
    )
    feed = models.IntegerField(null=True, blank=True)
    feed_provider_id = models.CharField(max_length=64, blank=True)
    feed_provider_url = models.URLField(max_length=500, blank=True)

    # --- Basic info -----------------------------------------------------
    property_name = models.CharField(max_length=255, blank=True)
    property_slug = models.SlugField(max_length=255, blank=True)
    property_type = models.CharField(max_length=100, blank=True)
    property_type_category = models.CharField(max_length=100, blank=True)

    # --- Location -----------------------------------------------------
    city = models.CharField(max_length=150, blank=True)
    country = models.CharField(max_length=150, blank=True)
    country_code = models.CharField(max_length=5, blank=True)
    location_display = models.CharField(max_length=255, blank=True)
    partner_location_id = models.CharField(max_length=64, blank=True)
    # Real geographic point now that PostGIS + GEOS are available (see
    # Dockerfile). geography=True stores it as the `geography` type,
    # so distance queries (e.g. "within 10km") return real-world meters
    # directly, without needing to project planar coordinates first.
    # Django accepts the source's raw EWKT string directly on assignment
    # (e.g. "SRID=4326;POINT (-88.001641 17.882912)") — no manual parsing
    # needed in processor.py, GEOS parses it automatically.
    latlon = gis_models.PointField(srid=4326, geography=True, null=True, blank=True)

    # --- Ratings & size -----------------------------------------------
    star_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    review_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    review_score_general = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    number_of_review = models.PositiveIntegerField(default=0)
    bedroom_count = models.PositiveSmallIntegerField(null=True, blank=True)
    bathroom_count = models.PositiveSmallIntegerField(null=True, blank=True)
    occupancy = models.PositiveSmallIntegerField(null=True, blank=True)
    max_occupancy = models.PositiveSmallIntegerField(null=True, blank=True)

    # --- Pricing & stay rules -----------------------------------------------
    currency = models.CharField(max_length=3, blank=True, default="USD")
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Source `usd_price`.",
    )
    min_stay = models.PositiveSmallIntegerField(default=1)

    # --- Media -----------------------------------------------------
    feature_image = models.URLField(max_length=500, blank=True)
    images = models.JSONField(default=list, blank=True)

    # --- Nested source data, stored as-is -----------------------------------------------
    amenities = models.JSONField(default=list, blank=True)
    amenity_categories = models.JSONField(default=list, blank=True)
    policy = models.JSONField(default=dict, blank=True)
    distances = models.JSONField(default=dict, blank=True)
    property_flags = models.JSONField(default=dict, blank=True)

    # --- Status -----------------------------------------------------
    is_published = models.BooleanField(default=True)

    # --- Source timestamps (from the JSON itself, NOT our own bookkeeping) -----------------------------------------------
    source_created_at = models.DateTimeField(null=True, blank=True)
    source_updated_at = models.DateTimeField(null=True, blank=True)

    # --- Our own bookkeeping -----------------------------------------------
    raw_data = models.JSONField(
        default=dict, blank=True, help_text="Full original JSON item, kept for reference."
    )
    last_synced_at = models.DateTimeField(
        auto_now=True, help_text="When we last imported/updated this row."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_synced_at"]
        verbose_name_plural = "rental properties"

    def __str__(self):
        return f"{self.external_id} — {self.property_name}"