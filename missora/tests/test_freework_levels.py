import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from src import french_jobs
from src.opportunity_fit import qualify_offer

PAGE = '<script id="__NUXT_DATA__" type="application/json">' + json.dumps(
    [{"job": 1}, {"title": 2, "experienceLevel": 3}, "Développeur Full Stack Java/ React.JS(H/F)", "senior"]) + '</script>'


class FreeworkLevelTest(unittest.TestCase):
    def test_reads_the_level_from_the_offer_page(self):
        self.assertEqual(french_jobs.parse_freework_level(PAGE), "senior")
        self.assertIsNone(french_jobs.parse_freework_level("<html></html>"))

    def test_senior_offer_gets_five_years_and_each_page_is_read_once(self):
        offer = {"source": "freework", "url": "https://www.free-work.com/x", "verdict": "prep"}
        pages = []
        with TemporaryDirectory() as folder, mock.patch.object(french_jobs, "LEVELS_PATH", Path(folder) / "levels.json"), \
                mock.patch.object(french_jobs.time, "sleep"):
            french_jobs.add_freework_levels([offer], fetch=lambda url: pages.append(url) or PAGE)
            again = {"source": "freework", "url": "https://www.free-work.com/x"}
            french_jobs.add_freework_levels([again], fetch=lambda url: pages.append(url) or PAGE)
        self.assertEqual((offer["experience_min"], again["experience_min"], len(pages)), (5, 5, 1))

    def test_five_years_or_more_is_rejected(self):
        truth = json.loads(Path("data/truth.json").read_text())
        search = json.loads(Path("data/search_profile.json").read_text())
        offer = {"title": "Développeur Full Stack Java/ React.JS(H/F)", "description": "React, Java, Spring Boot. " * 20,
                 "contract": "Freelance", "url": "https://www.free-work.com/x", "source": "freework", "location": "Paris",
                 "remote": "partial", "experience_min": 5, "days_ago": 1}
        qualify_offer(offer, truth, search)
        self.assertEqual(offer["fit_status"], "exclude")
        self.assertEqual(offer["verdict"], "skip")


if __name__ == "__main__":
    unittest.main()
