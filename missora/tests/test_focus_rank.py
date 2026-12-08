import unittest

from src.document_quality import normalized
from src.opportunity_fit import experience_band, focus_rank, offer_order_key, rate_floor, verdict

SEARCH = {"gap_terms": ["next.js", "node.js", "aws", ".net", "react native", "go"], "focus_stacks": ["React", "Java"], "focus_max_experience": 2, "experience_years": 3,
          "min_daily_rate": 300, "min_daily_rate_outside_paris": 200, "preferred_cities": ["Paris", "Île-de-France"]}


def offer(title, description="", gaps=None, years=None):
    return {"title": title, "description": description, "fit_gaps": gaps or [], "experience_min": years}


class FocusRankTest(unittest.TestCase):
    def test_react_comes_before_java(self):
        self.assertEqual(focus_rank(offer("Développeur Fullstack Java / React (H/F)"), SEARCH)[0], 1)
        self.assertEqual(focus_rank(offer("Développeur Java Spring Boot - Banque"), SEARCH)[0], 2)
        self.assertEqual(focus_rank(offer("Ingénieur DevOps"), SEARCH)[0], 3)

    def test_react_interface_in_the_job_counts_without_the_title(self):
        job = offer("Intermediate Software Engineer", "You will develop the admin interface in React for restaurants.")
        self.assertEqual(focus_rank(job, SEARCH)[0], 1)

    def test_mobile_native_javascript_and_foreign_stacks_do_not_count(self):
        self.assertEqual(focus_rank(offer("Développeur React Native"), SEARCH)[0], 3)
        self.assertEqual(focus_rank(offer("Mobile React Software Engineer"), SEARCH)[0], 3)
        self.assertEqual(focus_rank(offer("Développeur JavaScript"), SEARCH)[0], 3)
        dotnet = offer("Développeur .NET React", gaps=["Cœur du poste hors de ton profil : .net"])
        self.assertEqual(focus_rank(dotnet, SEARCH)[0], 3)

    def test_experience_within_two_years_first_and_zero_means_unknown(self):
        self.assertEqual(experience_band(offer("Dev React", years=2), SEARCH), 0)
        self.assertEqual(experience_band(offer("Dev React junior", years=0), SEARCH), 0)
        self.assertEqual(experience_band(offer("Dev React", years=0), SEARCH), 1)
        self.assertEqual(experience_band(offer("Dev React", years=3), SEARCH), 2)
        self.assertEqual(experience_band(offer("Dev React", years=5), SEARCH), 3)


class CodexReviewRegressionTest(unittest.TestCase):
    def test_react_native_in_description_or_hyphenated_title_is_not_react(self):
        mobile = offer("Software Engineer", "Build the mobile interface in React Native for our app.")
        self.assertEqual(focus_rank(mobile, SEARCH)[0], 3)
        self.assertEqual(focus_rank(offer("Développeur React-Native"), SEARCH)[0], 3)

    def test_alias_of_a_missing_technology_in_the_title(self):
        self.assertEqual(focus_rank(offer("Développeur Web React JS / Next JS"), SEARCH)[0], 3)
        self.assertEqual(focus_rank(offer("Développeur React / Node.js"), SEARCH)[0], 3)

    def test_a_stated_number_beats_junior(self):
        self.assertEqual(experience_band(offer("Développeur React junior", years=3), SEARCH), 2)

    def test_suburbs_without_department_code_keep_the_paris_floor(self):
        for town in ("Courbevoie", "Nanterre", "Saint-Denis", "La Défense"):
            self.assertEqual(rate_floor(normalized(town), "partial", SEARCH), 300, town)

    def test_one_order_freelance_before_salaried_and_400_before_300(self):
        base = {"focus_rank": 1, "experience_band": 1, "opportunity_priority": 100, "days_ago": 1}
        cdi = dict(base, contract_band=2, rate_bonus=0)
        low = dict(base, contract_band=0, rate_bonus=0, days_ago=0)
        high = dict(base, contract_band=0, rate_bonus=1, days_ago=3)
        self.assertEqual(sorted([cdi, low, high], key=offer_order_key), [high, low, cdi])


def judged(gaps=(), focus=1, status="review", tier="strong", band=1, rate=None, years=None):
    return {"fit_gaps": list(gaps), "focus_rank": focus, "fit_status": status, "fit_tier": tier, "experience_band": band,
            "daily_rate_max": rate, "experience_min": years, "focus_reason": "Mission React" if focus == 1 else "Mission Java"}


class VerdictTest(unittest.TestCase):
    def test_react_mission_with_only_routine_unknowns_is_a_go(self):
        self.assertEqual(verdict(judged(["Expérience minimale non précisée", "Ouverture et conditions à confirmer sur la fiche source"], tier="review")),
                         ("go", "Rien de bloquant. Demande le TJM dans ton message"))
        self.assertEqual(verdict(judged(rate=550))[1], "Rien de bloquant, jusqu'à 550 € par jour")

    def test_one_technology_named_in_the_text_is_a_point_to_prepare_not_a_reject(self):
        kind, reason = verdict(judged(["Technologies demandées non attestées : aws"], tier="review", rate=550))
        self.assertEqual(kind, "prep")
        self.assertIn("aws", reason)

    def test_low_rate_too_many_years_or_foreign_title_stack_means_do_not_send(self):
        self.assertEqual(verdict(judged(["TJM bas : 250 € par jour"]))[0], "skip")
        self.assertEqual(verdict(judged(band=3, years=6)), ("skip", "6 ans minimum demandés"))
        self.assertEqual(verdict(judged(["Compétences du titre non attestées : .net"], focus=3, tier="review"))[0], "skip")

    def test_four_years_on_react_or_java_is_worth_a_try_but_five_is_not(self):
        kind, reason = verdict(judged(["4 ans demandés : tente ta chance"], band=3, years=4))
        self.assertEqual(kind, "try")
        self.assertIn("JO 2024", reason)
        self.assertEqual(verdict(judged(["4 ans demandés : tente ta chance"], focus=3, band=3, years=4))[0], "skip")
        self.assertEqual(verdict(judged(band=3, years=5))[0], "skip")
        tried, sure = {"verdict": "try", "focus_rank": 1}, {"verdict": "prep", "focus_rank": 2}
        self.assertEqual(sorted([tried, sure], key=offer_order_key), [sure, tried])

    def test_a_fitting_offer_outside_react_and_java_is_kept_aside(self):
        self.assertEqual(verdict(judged(focus=3, status="priority", tier="priority"))[0], "maybe")

    def test_offers_to_send_come_before_the_rest_whatever_the_stack(self):
        java_go = {"verdict": "go", "focus_rank": 2}
        react_skip = {"verdict": "skip", "focus_rank": 1}
        self.assertEqual(sorted([react_skip, java_go], key=offer_order_key), [java_go, react_skip])


class RateFloorTest(unittest.TestCase):
    def test_paris_area_and_remote_keep_the_paris_floor(self):
        self.assertEqual(rate_floor(normalized("75002, Paris"), "", SEARCH), 300)
        self.assertEqual(rate_floor(normalized("92 - Courbevoie"), "", SEARCH), 300)
        self.assertEqual(rate_floor(normalized("Lyon"), "full", SEARCH), 300)

    def test_other_cities_accept_a_lower_rate(self):
        self.assertEqual(rate_floor(normalized("Lyon, Auvergne-Rhône-Alpes"), "partial", SEARCH), 200)


if __name__ == "__main__":
    unittest.main()


class MobilityTest(unittest.TestCase):
    def test_mobility_covers_france_only(self):
        import json
        from pathlib import Path
        from src.opportunity_fit import qualify_offer
        truth = json.loads(Path("data/truth.json").read_text())
        search = {**json.loads(Path("data/search_profile.json").read_text()), "mobility": True}
        base = {"title": "Java Developer", "description": "Java, Spring Boot. " * 20, "contract": "Freelance",
                "url": "https://x", "source": "freework", "remote": "partial", "days_ago": 1}
        abroad = qualify_offer(dict(base, location="Bely, Oblast de Tver, Russie"), truth, search)
        self.assertEqual(abroad["fit_status"], "exclude")
        rennes = qualify_offer(dict(base, location="Rennes, Bretagne"), truth, search)
        self.assertNotEqual(rennes["fit_status"], "exclude")


class StretchExperienceTest(unittest.TestCase):
    def test_four_years_on_the_profile_stack_is_tried_five_is_refused(self):
        import json
        from pathlib import Path
        from src.opportunity_fit import qualify_offer
        truth = json.loads(Path("data/truth.json").read_text())
        search = json.loads(Path("data/search_profile.json").read_text())
        text = "Mission Java Spring Boot et React, API REST, Docker, GitLab CI/CD. " * 6
        base = {"title": "Développeur Java React", "contract": "Freelance", "url": "https://x", "source": "freework",
                "remote": "partial", "days_ago": 1, "location": "75002, Paris", "daily_rate_max": 450}
        four = qualify_offer(dict(base, description=text + " Expérience de 4 ans minimum."), truth, search)
        self.assertEqual(four["verdict"], "try", four.get("fit_gaps"))
        five = qualify_offer(dict(base, description=text + " Expérience de 5 ans minimum."), truth, search)
        self.assertEqual(five["verdict"], "skip")


class CompanyFeedAgeTest(unittest.TestCase):
    def test_an_old_date_on_a_company_feed_is_not_an_expired_offer(self):
        import json
        from pathlib import Path
        from src.opportunity_fit import qualify_offer
        truth = json.loads(Path("data/truth.json").read_text())
        search = json.loads(Path("data/search_profile.json").read_text())
        base = {"title": "Développeur Java React", "description": "Java Spring Boot et React, API REST, Docker. " * 6,
                "contract": "CDI", "url": "https://x", "remote": "partial", "days_ago": 60, "location": "Paris"}
        self.assertNotIn("Annonce expirée ou publiée depuis plus de 30 jours", qualify_offer(dict(base, source="company"), truth, search)["fit_gaps"])
        self.assertEqual(qualify_offer(dict(base, source="freework"), truth, search)["fit_status"], "exclude")

    def test_a_salaried_go_asks_for_the_salary_not_the_rate(self):
        self.assertEqual(verdict({**judged(), "contract_band": 2}), ("go", "Rien de bloquant. Demande la fourchette de salaire"))
