"""
Tests for properties/services/processor.py

The point of these tests: don't trust the processor because it "ran
without an error" — trust it because specific inputs produce specific,
checked outputs. Each test below asserts an exact expected value.

Run with:
    python manage.py test properties.tests.test_processor -v 2
"""

from django.test import SimpleTestCase

from properties.services.processor import process_rental_property


# A trimmed-down but real sample, matching the finalized field list you
# received from your senior. Kept as a module-level constant so every
# test can reuse it without repeating the JSON.
SAMPLE_RAW = {
    "id": "BC-10178627",
    "amenities": ["Internet", "Wifi", "Swimming pool"],
    "amenity_categories": ["Internet", "Pool"],
    "bathroom_count": 3,
    "bedroom_count": 3,
    "policy": {"pet_policy": "Pets are not allowed", "cancellation_policy": "free_cancellation"},
    "city": "San Pedro",
    "country": "Belize",
    "country_code": "BZ",
    "display": "Boca Ciega, San Pedro, Belize District, Belize",
    "partner_location_id": "-1150308",
    "feature_image": "https://example.com/image.jpg",
    "feed": 11,
    "feed_provider_id": "10178627",
    "feed_provider_url": "https://www.booking.com/hotel/bz/the-lor-e-lei-house.html",
    "latlon": "SRID=4326;POINT (-88.001641 17.882912)",
    "max_occupancy": 6,
    "min_stay": 1,
    "number_of_review": 0,
    "occupancy": 6,
    "property_name": "The Lor-E-Lei House",
    "property_type": "Holiday homes",
    "property_type_category": "House",
    "review_score_general": "0.00",
    "review_score": 0,
    "star_rating": 0,
    "currency": "USD",
    "usd_price": 429.3,
    "images": ["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
    "property_slug": "the-lor-e-lei-house",
    "distances": {},
    "property_flags": {"eco_friendly": False, "is_pet_friendly": False},
    "published": True,
    "created_at": "2023-09-01T04:41:46.152072-07:00",
    "updated_at": "2026-07-08T00:01:02.265305-07:00",
}


class ProcessRentalPropertyTests(SimpleTestCase):
    """
    SimpleTestCase, not TestCase — the processor never touches the
    database, so there's no need to spin up test DB transactions for
    these. Using the lighter base class makes that guarantee explicit
    and makes the tests run faster.
    """

    def test_identity_fields_are_copied_correctly(self):
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["external_id"], "BC-10178627")
        self.assertEqual(result["feed"], 11)
        self.assertEqual(result["feed_provider_id"], "10178627")

    def test_latlon_string_is_parsed_into_separate_lat_and_lon(self):
        result = process_rental_property(SAMPLE_RAW)
        # Source string is "POINT (longitude latitude)" — easy to swap
        # these by accident, so pin down the exact expected values.
        self.assertAlmostEqual(result["latitude"], 17.882912)
        self.assertAlmostEqual(result["longitude"], -88.001641)

    def test_missing_latlon_produces_none_not_a_crash(self):
        raw = {**SAMPLE_RAW, "latlon": None}
        result = process_rental_property(raw)
        self.assertIsNone(result["latitude"])
        self.assertIsNone(result["longitude"])

    def test_malformed_latlon_produces_none_not_a_crash(self):
        raw = {**SAMPLE_RAW, "latlon": "not a real coordinate string"}
        result = process_rental_property(raw)
        self.assertIsNone(result["latitude"])
        self.assertIsNone(result["longitude"])

    def test_zero_is_not_treated_as_missing(self):
        # Regression test for the real bug we caught: 'or None' patterns
        # were silently turning star_rating: 0 into None.
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["star_rating"], 0)

    def test_review_score_general_string_is_cast_to_a_number(self):
        # Source sends this as the *string* "0.00", not a number.
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["review_score_general"], 0.0)
        self.assertIsInstance(result["review_score_general"], float)

    def test_price_comes_from_usd_price(self):
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["price"], 429.3)

    def test_source_timestamps_are_parsed_to_datetimes(self):
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["source_created_at"].year, 2023)
        self.assertEqual(result["source_updated_at"].year, 2026)

    def test_missing_optional_fields_default_sensibly_not_crash(self):
        # Simulate a record missing most optional fields — this is the
        # realistic "bad data from the feed" case, not just a happy path.
        minimal_raw = {"id": "BC-99999999"}
        result = process_rental_property(minimal_raw)
        self.assertEqual(result["external_id"], "BC-99999999")
        self.assertEqual(result["amenities"], [])
        self.assertEqual(result["policy"], {})
        self.assertEqual(result["property_flags"], {})
        self.assertEqual(result["currency"], "USD")
        self.assertEqual(result["min_stay"], 1)
        self.assertIsNone(result["price"])
        self.assertIsNone(result["latitude"])

    def test_raw_data_keeps_the_full_original_record(self):
        result = process_rental_property(SAMPLE_RAW)
        self.assertEqual(result["raw_data"], SAMPLE_RAW)

    def test_output_keys_match_model_fields_exactly(self):
        """
        Every key the processor returns must be a real field on
        RentalProperty, or update_or_create(defaults=result) will
        blow up with a TypeError at import time, not at test time.
        """
        from properties.models import RentalProperty

        result = process_rental_property(SAMPLE_RAW)
        model_field_names = {f.name for f in RentalProperty._meta.get_fields()}
        unexpected_keys = set(result.keys()) - model_field_names
        self.assertEqual(
            unexpected_keys, set(),
            f"processor returned keys with no matching model field: {unexpected_keys}",
        )