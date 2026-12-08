"""Real cases of offers the triage got wrong, and rejections that must stay."""
import unittest

from src.opportunity_fit import qualify_offer
from src.search_profile import SOFTWARE_RULES

TRUTH = {
    "experiences": [{"stack": ["Java", "Spring Boot", "React", "TypeScript", "GraphQL", "Kubernetes", "OpenShift", "Docker", "Ansible", "GitLab", "Python"]}],
    "skills": {},
}
SEARCH = {**SOFTWARE_RULES, "experience_years": 3, "mastered": ["Java", "Spring Boot", "React", "TypeScript"], "notions": [], "min_daily_rate": 300}
LONG = " Mission au sein d'une équipe produit, avec des livraisons régulières et un accompagnement des équipes. " * 3


def triage(title, description, location="Paris, Île-de-France", remote="partial", **extra):
    offer = {"title": title, "description": description + LONG, "location": location, "remote": remote, "contract": "Freelance",
             "url": "https://example.com/offre", "source": "free-work", "company": "Exemple", "days_ago": 2, **extra}
    return qualify_offer(offer, TRUTH, dict(SEARCH))


def gaps(offer):
    return " | ".join(offer["fit_gaps"])


class Contract(unittest.TestCase):
    def test_cdi_in_the_text_stops_a_freelance_label(self):
        offer = triage("Développeur Java", "Java et Kubernetes. Vous rejoignez la société en CDI cadre.")
        self.assertIn("annonce un CDI", gaps(offer))
        self.assertNotEqual(offer["fit_tier"], "strong")

    def test_cdi_or_freelance_stays_a_good_lead_with_a_question(self):
        offer = triage("DevOps", "Type de contrat : CDI / Freelance. Kubernetes, Ansible, GitLab.")
        self.assertIn("voie indépendante à confirmer", gaps(offer))
        self.assertEqual(offer["fit_tier"], "strong")

    def test_cdi_with_freelance_in_the_text_is_not_flagged_as_salaried(self):
        offer = triage("Développeur Java", "Mission freelance longue, possibilité de passer en CDI ensuite. Java, Spring Boot.")
        self.assertNotIn("annonce un CDI", gaps(offer))


class CoreOfTheJob(unittest.TestCase):
    def test_shopify_named_throughout_outweighs_shared_keywords(self):
        offer = triage("Developer", "React and TypeScript. Build a Shopify storefront, Shopify themes and Shopify apps.", remote="full")
        self.assertIn("shopify", gaps(offer))
        self.assertNotEqual(offer["fit_tier"], "strong")

    def test_playwright_in_the_title(self):
        offer = triage("Développeur Automaticien de Tests Playwright", "Stack principale : Playwright, TypeScript, GitLab.")
        self.assertIn("playwright", gaps(offer))

    def test_essential_tool_is_not_covered_by_a_neighbour(self):
        offer = triage("Ingénieur Ansible", "Compétences clés indispensables : Ansible, AWX. Administration de la plateforme.")
        self.assertIn("awx", gaps(offer))

    def test_mostly_another_framework_is_rejected(self):
        offer = triage("Développeur Java", "Le poste est majoritairement Angular, avec un peu de Java ponctuel.")
        self.assertEqual(offer["fit_status"], "exclude")

    def test_optional_mention_stays_harmless(self):
        offer = triage("Développeur Java", "Java, Spring Boot, Kubernetes. Connaître Angular serait apprécié.")
        self.assertNotIn("Cœur du poste", gaps(offer))
        self.assertEqual(offer["fit_tier"], "strong")

    def test_vue_is_not_a_word_of_french_prose(self):
        offer = triage("Développeur Java", "Java, Spring Boot. Compétences obligatoires en vue de la mise en production.")
        self.assertNotIn("Cœur du poste", gaps(offer))

    def test_a_tool_the_person_knows_is_never_a_gap(self):
        offer = triage("Développeur Angular", "Angular indispensable.")
        known = qualify_offer({**offer, "fit_gaps": []}, TRUTH, {**SEARCH, "mastered": ["Angular", "Java"]})
        self.assertNotIn("Cœur du poste", gaps(known))


class Specialist(unittest.TestCase):
    def test_security_expert_is_not_a_strong_lead(self):
        offer = triage("Ingénieur en sécurité Opérationnelle", "Nous recherchons un expert sécurité OpenShift. Vous serez le/la référent(e) technique. Kubernetes, Docker.")
        self.assertIn("spécialiste", gaps(offer))
        self.assertNotEqual(offer["fit_tier"], "strong")

    def test_a_bonus_posture_or_a_passing_task_is_not_a_specialist_post(self):
        for text in ("Kubernetes, Docker. Niveau 3 apprécié : posture de référent ou de transmission.",
                     "Kubernetes, Docker. Participation à la maintenance du control plane."):
            self.assertNotIn("spécialiste", gaps(triage("DevOps", text)), text)


class Level(unittest.TestCase):
    def test_confirmed_in_the_title_is_a_question_not_a_rejection(self):
        offer = triage("Développeur Java confirmé", "Java, Spring Boot, React.")
        self.assertEqual(offer["fit_status"], "review")
        self.assertIn("niveau à vérifier", gaps(offer))

    def test_confirmed_in_the_text_is_visible(self):
        offer = triage("Ingénieur DevOps", "Nous recherchons un ingénieur DevOps confirmé. Kubernetes, Docker.")
        self.assertIn("niveau à vérifier", gaps(offer))
        self.assertNotEqual(offer["fit_tier"], "strong")

    def test_senior_in_the_title_stays_rejected(self):
        self.assertEqual(triage("Développeur Java Senior", "Java.")["fit_status"], "exclude")

    def test_several_levels_keep_the_lead_with_a_question(self):
        offer = triage("DevOps", "Nous recherchons des consultants DevOps junior, confirmé et senior. Kubernetes, Docker, Ansible.")
        self.assertIn("Plusieurs niveaux", gaps(offer))
        self.assertEqual(offer["fit_tier"], "strong")

    def test_five_years_required_is_rejected_but_wished_range_is_kept(self):
        self.assertEqual(triage("Développeur Java", "Java. Expérience de 6 ans minimum.")["fit_status"], "exclude")
        kept = triage("Développeur Java", "Java, Spring Boot, React. 3 à 5 ans d'expérience idéalement.")
        self.assertNotEqual(kept["fit_status"], "exclude")

    def test_mission_length_is_not_experience(self):
        offer = triage("Développeur Java", "Java, Spring Boot. Mission de 3 ans renouvelable.")
        self.assertFalse(offer.get("experience_min"))


class TitlesAndPlaces(unittest.TestCase):
    def test_devsecops_title_reaches_review(self):
        offer = triage("Consultant DevSecOps : Kubernetes, Docker", "CI/CD, scans Docker, GitLab.")
        self.assertNotEqual(offer["fit_status"], "exclude")

    def test_devsecops_requiring_senior_years_stays_rejected(self):
        offer = triage("DevSecOps OpenShift", "OpenShift, expertise sécurité impérative. 6 ans d'expérience minimum.")
        self.assertEqual(offer["fit_status"], "exclude")

    def test_paris_region_departments_are_accepted(self):
        for place in ("Val-d'Oise, France", "Val-d’Oise, France", "Essonne, France", "Hauts-de-Seine, France"):
            offer = triage("Intégrateur Systèmes Linux", "Ansible, CI/CD, GitLab, Docker.", location=place)
            self.assertNotEqual(offer["fit_status"], "exclude", place)

    def test_far_city_without_remote_stays_rejected(self):
        self.assertEqual(triage("Développeur Java", "Java.", location="Toulouse, France")["fit_status"], "exclude")


class Rates(unittest.TestCase):
    def test_range_crossing_the_floor_ranks_below_a_range_above_it(self):
        above = triage("Développeur Java", "Java, Spring Boot.", salary="400-500 €/j")
        crossing = triage("Développeur Java", "Java, Spring Boot.", salary="250-500 €/j")
        self.assertFalse(crossing["rate_low"])
        self.assertLess(crossing["opportunity_priority"], above["opportunity_priority"])

    def test_foreign_or_annual_amount_is_not_a_daily_rate(self):
        for salary in ("£600 per day", "45000 €/an"):
            self.assertIsNone(triage("Développeur Java", "Java.", salary=salary).get("daily_rate_min"), salary)

    def test_every_verdict_names_its_rules(self):
        self.assertTrue(triage("Développeur Java", "Java.")["fit_rules_version"])


class GeneralProfile(unittest.TestCase):
    def test_other_professions_are_not_affected(self):
        search = {"domain": "general", "target_titles": ["infirmier"], "contract_types": ["cdi"], "accept_remote": False,
                  "accepted_cities": ["lyon"], "mastered": ["soins"]}
        offer = qualify_offer({"title": "Infirmier référent technique", "description": "Soins et hardening. Angular indispensable. " + LONG, "location": "Lyon",
                               "contract": "CDI", "url": "https://example.com/1", "source": "x", "days_ago": 1}, {"experiences": [], "skills": {}}, search)
        self.assertNotIn("spécialiste", gaps(offer))
        self.assertNotIn("Cœur du poste", gaps(offer))


if __name__ == "__main__":
    unittest.main()
