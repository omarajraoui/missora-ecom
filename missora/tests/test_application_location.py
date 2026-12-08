import os
import tempfile
import unittest

from src.tracker import fill_locations, get_application, record_sent_application


class ApplicationLocationTest(unittest.TestCase):
    def test_sent_application_keeps_the_offer_location(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "a.db")
            app = record_sent_application("LeHibou", "AMOA junior", "https://x/1", location="Brest, Bretagne", db_path=db)
            self.assertEqual(get_application(app["id"], db)["location"], "Brest, Bretagne")

    def test_missing_locations_are_filled_from_scanned_offers_by_link(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "a.db")
            app = record_sent_application("STORM", "Dev Java React", "https://x/2", db_path=db)
            self.assertEqual(fill_locations([{"url": "https://x/2", "location": "75002, Paris"}], db), 1)
            self.assertEqual(get_application(app["id"], db)["location"], "75002, Paris")


if __name__ == "__main__":
    unittest.main()
