"""
Tests for properties/services/file_locator.py

These build a throwaway fake folder structure in a temp directory for
each test, point BOOKING_DATA_DIR at it via override_settings, and
confirm the locator finds exactly the files it should. This means the
tests never touch your real booking/ data and never leave anything
behind on disk.

Run with:
    python manage.py test properties.tests.test_file_locator -v 2
"""

import json
import tempfile
from pathlib import Path

from django.test import SimpleTestCase, override_settings

from properties.services import file_locator


class FileLocatorTests(SimpleTestCase):

    def setUp(self):
        # Fresh temp folder per test — nothing carries over between tests,
        # and it's cleaned up automatically even if a test fails.
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)
        self.data_dir = Path(self._tmp_dir.name)

    def _write_json(self, relative_path: str, content):
        file_path = self.data_dir / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(json.dumps(content))

    def test_get_changed_property_ids_reads_the_changelog_file(self):
        self._write_json("changelog/20260708/booking_changed_20260708.json", [111, 222])
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            ids = file_locator.get_changed_property_ids("20260708")
        self.assertEqual(ids, [111, 222])

    def test_get_changed_property_ids_returns_empty_list_if_file_missing(self):
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            ids = file_locator.get_changed_property_ids("20990101")
        self.assertEqual(ids, [])

    def test_list_feed_files_finds_files_in_the_right_bucket(self):
        self._write_json(
            "accommodation_details/20260708/changed/booking_details_20260708_changed_0.json",
            {"rental_property": {"id": "BC-1"}},
        )
        self._write_json(
            "accommodation_details/20260708/opened/booking_details_20260708_opened_0.json",
            {"rental_property": {"id": "BC-2"}},
        )
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            changed_files = file_locator.list_feed_files("accommodation_details", "20260708", "changed")
            opened_files = file_locator.list_feed_files("accommodation_details", "20260708", "opened")

        self.assertEqual(len(changed_files), 1)
        self.assertEqual(len(opened_files), 1)
        self.assertIn("changed_0.json", str(changed_files[0]))

    def test_list_feed_files_returns_empty_list_if_folder_missing(self):
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            files = file_locator.list_feed_files("accommodation_details", "20990101", "changed")
        self.assertEqual(files, [])

    def test_read_feed_records_unwraps_rental_property_key(self):
        self._write_json(
            "accommodation_details/20260708/changed/booking_details_20260708_changed_0.json",
            {"rental_property": {"id": "BC-1", "property_name": "Test House"}},
        )
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            records = list(file_locator.read_feed_records("accommodation_details", "20260708", "changed"))

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], "BC-1")
        self.assertEqual(records[0]["property_name"], "Test House")

    def test_iter_all_accommodation_details_combines_changed_and_opened(self):
        self._write_json(
            "accommodation_details/20260708/changed/booking_details_20260708_changed_0.json",
            {"rental_property": {"id": "BC-1"}},
        )
        self._write_json(
            "accommodation_details/20260708/opened/booking_details_20260708_opened_0.json",
            {"rental_property": {"id": "BC-2"}},
        )
        with override_settings(BOOKING_DATA_DIR=str(self.data_dir)):
            records = list(file_locator.iter_all_accommodation_details("20260708"))

        ids = {record["id"] for record in records}
        self.assertEqual(ids, {"BC-1", "BC-2"})