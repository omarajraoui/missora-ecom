"""France Travail pages: read only the offer's own facts, never those of the neighbouring offers."""
import unittest
from unittest.mock import Mock, patch

from src.opportunity_fit import daily_rate, qualify_offer
from src.scraper import enrich_francetravail_offers, parse_france_travail_meta, scrape_offer_detail
from src.search_profile import SOFTWARE_RULES

PAGE = """<html><head><meta name="description" content="{meta}"></head><body>
<div class="block-actions"><div class="title">{title}</div><p class="location">75 - Paris</p></div>
<div class="block-other-offers"><h2>D'autres offres peuvent vous intéresser :</h2>
<ul><li class="result"><a class="media"><div class="media-body"><p class="description">Technicien Helpdesk, gestion du parc.</p></div></a></li></ul></div>
</body></html>"""
META = "Offre publiée il y a 3 jours - CDI - Salaire : Annuel de 104000.0 Euros à 124800.0 Euros - 75 - Paris - 8475681"
TRUTH = {"experiences": [{"stack": ["Java", "Spring Boot", "Python"]}], "skills": {}}
SEARCH = {**SOFTWARE_RULES, "mastered": ["Java", "Spring Boot"], "notions": [], "min_daily_rate": 300}


def page(title, meta=META):
    return Mock(status_code=200, text=PAGE.format(title=title, meta=meta))


class Page(unittest.TestCase):
    @patch("src.scraper.requests.get")
    def test_neighbouring_offer_is_never_read_as_the_description(self, get):
        get.return_value = page("Développeur Java (IT) / Freelance (H/F)")
        detail = scrape_offer_detail("https://candidat.francetravail.fr/offres/recherche/detail/8475681")
        self.assertEqual(detail["description"], "")
        self.assertEqual(detail["title"], "Développeur Java (IT) / Freelance (H/F)")
        self.assertEqual((detail["contract"], detail["salary"], detail["days_ago_override"]), ("CDI", "104 000 à 124 800 € par an", 3))

    def test_meta_variants(self):
        self.assertEqual(parse_france_travail_meta("Offre publiée hier - CDD - 69 - Lyon - 1"), {"days_ago": 1, "contract": "CDD", "salary": ""})
        self.assertEqual(parse_france_travail_meta("Offre publiée aujourd'hui - Intérim - Salaire : Mensuel de 2500.0 Euros - 59 - Lille - 1"),
                         {"days_ago": 0, "contract": "Intérim", "salary": "2 500 € par mois"})
        self.assertEqual(parse_france_travail_meta("Offre publiée il y a 3 jours - CDI - Salaire : 2000-2800 £ / week - 75 - Paris - 8")["salary"], "2000-2800 £ / week")
        self.assertEqual(parse_france_travail_meta(""), {"days_ago": None, "contract": "", "salary": ""})


class Contract(unittest.TestCase):
    def enrich(self, title):
        offer = {"source": "francetravail", "title": "", "url": "https://candidat.francetravail.fr/offres/recherche/detail/1", "contract": "", "description": "", "_needs_detail": True}
        with patch("src.scraper.requests.get", return_value=page(title)), patch("src.scraper.time.sleep"):
            return enrich_francetravail_offers([offer])[0]

    def test_freelance_title_keeps_the_lead_and_the_conflict(self):
        offer = self.enrich("Développeur Java (IT) / Freelance (H/F)")
        self.assertEqual((offer["contract"], offer["site_contract"]), ("Freelance", "CDI"))

    def test_plain_cdi_gets_its_real_contract(self):
        self.assertEqual(self.enrich("Développeur Java (H/F)")["contract"], "CDI")

    def test_conflict_is_a_question_not_a_strong_lead(self):
        offer = self.enrich("Développeur Java Spring Boot (IT) / Freelance (H/F)")
        offer.update(location="Paris", remote="partial", days_ago=3, description="Java et Spring Boot. " * 12)
        result = qualify_offer(offer, TRUTH, dict(SEARCH))
        self.assertEqual(result["fit_status"], "review")
        self.assertNotEqual(result["fit_tier"], "strong")
        self.assertIn("France Travail affiche CDI", " ".join(result["fit_gaps"]))

    def test_other_sources_are_untouched(self):
        offer = qualify_offer({"title": "Développeur Java", "description": "Java, Spring Boot. " * 12, "location": "Paris", "remote": "partial", "contract": "Freelance",
                               "url": "https://example.com/1", "source": "free-work", "days_ago": 1}, TRUTH, dict(SEARCH))
        self.assertNotIn("France Travail", " ".join(offer["fit_gaps"]))


class Rates(unittest.TestCase):
    def test_amounts_per_year_month_or_week_are_not_daily_rates(self):
        for salary in ("104 000 à 124 800 € par an", "2 500 € par mois", "2000-2800 £ / week", "2800 € / semaine", "1 500 € par mois"):
            self.assertIsNone(daily_rate({"salary": salary, "description": ""}), salary)

    def test_daily_rates_still_read(self):
        self.assertEqual(daily_rate({"salary": "400-550 €/j", "description": ""}), (400, 550))


if __name__ == "__main__":
    unittest.main()
