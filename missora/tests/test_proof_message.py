import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.application_message import MESSAGE_VERSION, factual_message, get_message, pick_proofs

TRUTH = {"profile": {"name": "Omar Ajraoui"}, "experiences": [
    {"id": "freelance", "company": "Indépendant", "employment_type": "Indépendant", "bullets_pool": {"tech": [
        "Mené la migration d'une plateforme e-commerce vers une architecture microservices Java Spring Boot, avec conception des API REST."]}},
    {"id": "atos", "company": "Atos", "employment_type": "Alternance", "bullets_pool": {"tech": [
        "Développé deux applications de monitoring (CAM et VAM) en React.js avec intégration GraphQL.",
        "Déployé les applications sur OpenShift et Kubernetes avec haute disponibilité."]}},
    {"id": "mobiblanc", "company": "Mobiblanc", "depth": "introductory", "bullets_pool": {"tech": ["Participé au développement d'interfaces web en React."]}},
]}
JAVA_REACT = {"title": "Développeur Java React (H/F)", "description": "Java, Spring Boot et React. AWS apprécié.", "location": "Paris",
              "contract": "Freelance", "fit_gaps": ["Technologies demandées non attestées : aws"], "url": "https://x"}


class ProofMessageTest(unittest.TestCase):
    def test_second_proof_covers_the_need_the_first_left_open(self):
        proofs = pick_proofs(JAVA_REACT, TRUTH["experiences"])
        self.assertEqual([exp["id"] for exp, _ in proofs], ["freelance", "atos"])
        self.assertIn("React", proofs[1][1])

    def test_every_claim_is_a_verbatim_profile_bullet_and_the_gap_becomes_a_question(self):
        message = factual_message(JAVA_REACT, TRUTH, "fr")
        self.assertIn("En indépendant, j’ai mené la migration", message)
        self.assertIn("Chez Atos, j’ai développé deux applications de monitoring", message)
        self.assertIn("Je n’ai pas encore utilisé AWS en projet", message)
        self.assertNotIn("H/F", message)
        self.assertNotIn("Mobiblanc", message)

    def test_unknown_rate_is_asked_when_nothing_is_missing(self):
        offer = dict(JAVA_REACT, fit_gaps=[])
        self.assertIn("Quel budget journalier", factual_message(offer, TRUTH, "fr", {"mobility": True, "available_from": "2026-11-07"}))

    def test_old_generic_drafts_are_rewritten_but_edited_ones_stay(self):
        with TemporaryDirectory() as folder:
            first = get_message(JAVA_REACT, TRUTH, folder, use_llm=False)
            path = next(Path(folder, "application_messages").glob("*.json"))
            path.write_text(json.dumps(dict(first, message="Mon expérience couvre notamment Java.", version=1)))
            self.assertEqual(get_message(JAVA_REACT, TRUTH, folder, use_llm=False)["version"], MESSAGE_VERSION)
            get_message(JAVA_REACT, TRUTH, folder, edited="Mon texte à moi", use_llm=False)
            self.assertEqual(get_message(JAVA_REACT, TRUTH, folder, use_llm=False)["message"], "Mon texte à moi")


if __name__ == "__main__":
    unittest.main()


class FrenchHeaderTest(unittest.TestCase):
    def test_react_and_java_offers_get_their_own_cv_header(self):
        from src.compiler import _french_header
        truth = {"document_preferences": {"fr_header": {"title": "Ingénieur DevOps"},
                                          "fr_header_by_focus": {"react": {"title": "Dév React"}, "java": {"title": "Dév Java"}}}}
        self.assertEqual(_french_header(truth, {"keywords": ["React", "Java"]})["title"], "Dév React")
        self.assertEqual(_french_header(truth, {"keywords": ["Spring Boot"]})["title"], "Dév Java")
        self.assertEqual(_french_header(truth, {"keywords": ["React Native"]})["title"], "Ingénieur DevOps")
        self.assertEqual(_french_header(truth, {"keywords": ["Kubernetes"]})["title"], "Ingénieur DevOps")


class MobilityMessageTest(unittest.TestCase):
    def test_an_offer_outside_paris_says_the_candidate_is_mobile_there(self):
        offer = dict(JAVA_REACT, location="Lille, Hauts-de-France", remote="partial")
        self.assertIn("mobile à Lille pour le présentiel demandé", factual_message(offer, TRUTH, "fr", {"mobility": True, "available_from": "2026-11-07"}))
        self.assertNotIn("mobile", factual_message(dict(offer, remote="full"), TRUTH, "fr"))


class OverleafTemplateTest(unittest.TestCase):
    def test_a_template_without_resume_commands_gets_them_and_its_lists(self):
        from src.compiler import with_resume_macros
        tex = "\\documentclass{article}\n\\begin{document}\n\\section{Exp}\n<<experiences>>\n\\section{Formation}\n<<education>>\n\\end{document}"
        out = with_resume_macros(tex)
        self.assertIn("\\providecommand{\\resumeSubheading}", out)
        self.assertEqual(out.count("\\resumeSubHeadingListStart"), 2 + 1)  # one definition, two lists
        master = "\\begin{document}\n\\resumeSubHeadingListStart\n\n<<experiences>>\n"
        self.assertEqual(with_resume_macros(master).count("\\resumeSubHeadingListStart\n\n<<experiences>>"), 1)


class OpenAICompatibleProviderTest(unittest.TestCase):
    def test_qwen_on_scaleway_is_called_with_the_env_key_and_json_mode(self):
        from unittest import mock
        from src import local_llm
        env = {"LLM_PROVIDER": "openai", "LLM_BASE_URL": "https://api.example/v1/", "LLM_API_KEY": "k", "LLM_MODEL": "qwen3-235b-a22b-instruct-2507", "LLM_MODEL_PRICES_JSON": '{"qwen3-235b-a22b-instruct-2507": [0.2, 0.8]}'}
        reply = mock.Mock(status_code=200)
        reply.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": '```json\n{"title_suggestion": "Dev"}\n```'}}]}
        with TemporaryDirectory() as budget_dir, mock.patch.dict("os.environ", {**env, "LLM_BUDGET_DIR": budget_dir}), mock.patch.object(local_llm.requests, "post", return_value=reply) as post:
            self.assertEqual(local_llm.call_json("p"), {"title_suggestion": "Dev"})
        url, kwargs = post.call_args[0][0], post.call_args[1]
        self.assertEqual(url, "https://api.example/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer k")
        self.assertEqual(kwargs["json"]["response_format"], {"type": "json_object"})

    def test_missing_configuration_or_refused_key_is_a_clear_error(self):
        from unittest import mock
        from src import local_llm
        with mock.patch.dict("os.environ", {"LLM_PROVIDER": "openai", "LLM_BASE_URL": "", "LLM_API_KEY": "", "LLM_MODEL": "",
                                            "OPENAI_BASE_URL": "", "OPENAI_API_KEY": "", "OPENAI_MODEL": ""}):
            with self.assertRaisesRegex(RuntimeError, "non configuré"):
                local_llm.call_json("p")
