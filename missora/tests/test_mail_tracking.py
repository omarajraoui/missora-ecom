import os
import tempfile
import unittest

from src.mail_tracking import classify, sync_messages
from src.tracker import list_applications

FREEWORK = {
    "id": "fw1", "sender": "jobs@free-work.com", "sender_name": "Free-Work", "date": "2026-11-04T00:35:55Z",
    "subject": "Confirmation de votre candidature Développeur Java / GraphQL",
    "body": "Votre candidature a bien été transmise ! Bonjour omar,\n\n Votre candidature a bien été transmise à "
            "[ODHCOM - FREELANCEREPUBLIK](https://www.free-work.com/fr/companies/freelancerepublik-2?mtm_campaign=x) le 04/11/2026 à 1:35.\n\n"
            "  Rappel de l’offre :\n\n- [ Développeur Java / GraphQL - Freelance - 12 mois - Paris, France ]"
            "(https://www.free-work.com/fr/tech-it/job-mission/developpeur-java-kotlin-groovy-scala/developpeur-java-graphql?mtm_campaign=x)",
}
FREEWORK_PLAIN_COMPANY = {
    "id": "fw2", "sender": "jobs@free-work.com", "date": "2026-11-05T13:41:00Z",
    "subject": "Confirmation de votre candidature DevOps",
    "body": "Votre candidature a bien été transmise à Mantra le 05/11/2026 à 14:40. Rappel de l’offre : "
            "- [ DevOps - Freelance, CDI - 12 mois - Paris ](https://www.free-work.com/fr/tech-it/job-mission/ingenieur-devops-cloud/devops-877?mtm_campaign=x)",
}
FREEWORK_SNIPPET_ONLY = {
    "id": "fw3", "sender": "jobs@free-work.com", "date": "2026-11-04T01:39:48Z",
    "subject": "Confirmation de votre candidature Assistant Chef de projet SI / AMOA junior (H/F)",
    "snippet": "Votre candidature a bien été transmise ! Free-Work Bonjour omar 👋, Votre candidature a bien été transmise à LeHibou le 04/11/2026 à 2:39. Rappel de l&#39;offre : Assistant Chef de projet SI / AMOA",
}
TEAMTAILOR_RECEIPT = {
    "id": "tt1", "sender": "yara@stormgroup-demo.teamtailor-mail.com", "sender_name": "Yara El Hajj - Storm Group",
    "date": "2026-10-30T15:00:40Z", "subject": "Storm Group | Votre candidature",
    "body": "Bonjour omar,\n\nNous avons reçu votre candidature pour le poste de Développeur Java React – H/F et vous remercions de votre intérêt pour Storm Group.\n\n"
            "Votre profil a retenu notre attention.\n\nNous tenons à préciser que sans retour de notre part sous 3 semaines, vous pourrez considérer que votre candidature n'a pas été retenue pour le poste.",
}
FREEWORK_STORM = {
    "id": "fw4", "sender": "jobs@free-work.com", "date": "2026-10-30T15:00:27Z",
    "subject": "Confirmation de votre candidature Développeur Java React – H/F",
    "snippet": "Votre candidature a bien été transmise à STORM GROUP le 30/10/2026 à 16:00. Rappel de l'offre : Développeur Java React – H/F - CDI",
}
LEHIBOU_REFUSAL = {
    "id": "lh1", "sender": "no-reply@lehibou.com", "sender_name": "LeHibou", "date": "2026-11-04T10:55:13Z",
    "subject": "👉 Votre candidature n'a pas été retenue",
    "body": "Bonjour omar !\n****\nSuite à votre candidature à la mission « Assistant Chef de projet SI / AMOA junior (H/F) » via TOIT, "
            "nous avons le regret de vous informer que votre profil n'a pas été retenu.\n****\n\nRaison du refus de la candidature :\n\n"
            "Localisation non appropriée par rapport à la localisation du client et au présentiel demandé.\n\nMission concernée :",
}
METEOJOB = {
    "id": "mj1", "sender": "ne-pas-repondre@meteojob.com", "date": "2026-11-04T00:40:04Z",
    "subject": '        Votre candidature a été envoyée à ESIC pour le poste de "Formateur / Formatrice en Intelligence Artificielle (Freelance)" ',
}
JOB_ALERT = {
    "id": "al1", "sender": "jobalerts-noreply@linkedin.com", "date": "2026-11-06T20:02:02Z",
    "subject": "IDEMIA recrute : Fullstack Developer", "snippet": "Salaire entre IDEMIA Fullstack Developer",
}
WELCOME_KIT_RECEIPT = {
    "id": "wk1", "sender": "visia-c6e8@candidates.welcomekit.co", "sender_name": "Équipe RH de Visian", "date": "2026-03-18T10:12:09Z",
    "subject": "Omar, candidature bien reçue pour Développeur Python Fullstack",
    "body": "Bonjour Omar, Nous avons bien reçu votre candidature pour le poste de \"Développeur Python Fullstack\", nous l'étudions avec attention",
}
TALEEZ_REFUSAL = {
    "id": "tz1", "sender": "applications@taleez.com", "sender_name": "WEBNET", "date": "2026-04-17T14:01:26Z",
    "subject": "Votre candidature chez WEBNET",
    "body": "Bonjour Omar , Merci pour le temps que vous nous avez accordé en postulant à notre offre de Développeur Javascript/Typescript H/F. "
            "Nous avons bien reçu et étudié votre candidature. Malheureusement, nous ne pouvons pas y donner suite.",
}


class ClassifyTest(unittest.TestCase):
    def test_free_work_confirmation_gives_company_date_and_offer_link(self):
        event = classify(FREEWORK)
        self.assertEqual(event["kind"], "sent")
        self.assertEqual(event["company"], "ODHCOM - FREELANCEREPUBLIK")
        self.assertEqual(event["role"], "Développeur Java / GraphQL")
        self.assertEqual(event["sent_at"], "2026-11-04")
        self.assertEqual(event["url"], "https://www.free-work.com/fr/tech-it/job-mission/developpeur-java-kotlin-groovy-scala/developpeur-java-graphql")

    def test_free_work_company_without_link_and_snippet_only(self):
        self.assertEqual(classify(FREEWORK_PLAIN_COMPANY)["company"], "Mantra")
        event = classify(FREEWORK_SNIPPET_ONLY)
        self.assertEqual((event["company"], event["sent_at"], event["url"]), ("LeHibou", "2026-11-04", ""))

    def test_receipt_warning_about_silence_is_not_a_refusal(self):
        event = classify(TEAMTAILOR_RECEIPT)
        self.assertEqual(event["kind"], "acknowledged")
        self.assertEqual(event["company"], "Storm Group")
        self.assertEqual(event["role"], "Développeur Java React – H/F")

    def test_refusal_keeps_mission_and_reason(self):
        event = classify(LEHIBOU_REFUSAL)
        self.assertEqual(event["kind"], "rejected")
        self.assertEqual(event["role"], "Assistant Chef de projet SI / AMOA junior (H/F)")
        self.assertIn("Localisation non appropriée", event["reason"])

    def test_other_platforms_and_alerts(self):
        self.assertEqual(classify(METEOJOB)["company"], "ESIC")
        self.assertIsNone(classify(JOB_ALERT))
        receipt = classify(WELCOME_KIT_RECEIPT)
        self.assertEqual((receipt["kind"], receipt["company"], receipt["role"]), ("acknowledged", "Visian", "Développeur Python Fullstack"))
        refusal = classify(TALEEZ_REFUSAL)
        self.assertEqual((refusal["kind"], refusal["company"]), ("rejected", "WEBNET"))


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.dir.name, "applications.db")

    def tearDown(self):
        self.dir.cleanup()

    def test_confirmation_then_receipt_then_refusal_make_two_cards(self):
        messages = [LEHIBOU_REFUSAL, FREEWORK_SNIPPET_ONLY, TEAMTAILOR_RECEIPT, FREEWORK_STORM, JOB_ALERT]
        summary = sync_messages(messages, db_path=self.db)
        apps = {a["company"]: a for a in list_applications(db_path=self.db)}
        self.assertEqual(len(apps), 2)
        self.assertEqual(apps["LeHibou"]["status"], "rejected")
        self.assertIn("Localisation", apps["LeHibou"]["notes"])
        self.assertEqual(apps["STORM GROUP"]["status"], "applied")
        self.assertEqual(apps["STORM GROUP"]["sent_at"], "2026-10-30")
        self.assertEqual(summary["ignored"], 1)

    def test_same_email_twice_changes_nothing(self):
        sync_messages([FREEWORK], db_path=self.db)
        summary = sync_messages([FREEWORK], db_path=self.db)
        self.assertEqual(summary["unchanged"], 1)
        self.assertEqual(len(list_applications(db_path=self.db)), 1)

    def test_link_found_in_stored_offers_when_email_has_none(self):
        offers = [{"title": "Assistant Chef de projet SI / AMOA junior (H/F)", "company": "LeHibou", "url": "https://example.test/offre"}]
        sync_messages([FREEWORK_SNIPPET_ONLY], db_path=self.db, offers=offers)
        self.assertEqual(list_applications(db_path=self.db)[0]["apply_link"], "https://example.test/offre")

    def test_two_offers_with_same_title_stay_apart_by_company(self):
        other = dict(FREEWORK_PLAIN_COMPANY, id="fw9", body=FREEWORK_PLAIN_COMPANY["body"].replace("Mantra", "Freelance.com").replace("devops-877", "devops-837"))
        sync_messages([FREEWORK_PLAIN_COMPANY, other], db_path=self.db)
        self.assertEqual(len(list_applications(db_path=self.db)), 2)

    def test_refusal_without_known_role_is_left_for_the_user(self):
        vague = dict(LEHIBOU_REFUSAL, id="lh2", body="Nous avons le regret de vous informer que votre candidature n'a pas été retenue.")
        summary = sync_messages([vague], db_path=self.db)
        self.assertEqual(len(summary["unmatched"]), 1)
        self.assertEqual(list_applications(db_path=self.db), [])

    def test_link_needs_exact_title_and_spacing_does_not_split_companies(self):
        offers = [{"title": "Développeur Java / GraphQL (IT) / Freelance", "company": "", "url": "https://example.test/autre"},
                  {"title": "Développeur Java / GraphQL", "company": "Freelance Republik", "url": "https://example.test/fr"}]
        message = dict(FREEWORK, id="fw10", body=FREEWORK["body"].split("Rappel")[0])
        sync_messages([message], db_path=self.db, offers=offers)
        self.assertEqual(list_applications(db_path=self.db)[0]["apply_link"], "https://example.test/fr")


if __name__ == "__main__":
    unittest.main()
