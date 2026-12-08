import json
import os
import tempfile
import unittest
from pathlib import Path

from src.fallback_cv import build_inspo, failure_reason, note_failure


class FallbackCvTest(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path("data/truth.json").read_text())
        self.offer = {"title": "Développeur Java Spring Boot - Banque", "company": "VISIAN", "location": "Paris",
                      "description": "Java, Spring Boot, microservices, Kubernetes, banque.", "contract": "Freelance", "url": "https://x"}

    def test_every_achievement_is_a_verbatim_profile_bullet(self):
        inspo = build_inspo(self.offer, self.truth)
        pools = {exp["id"]: exp["bullets_pool"]["tech"] for exp in self.truth["experiences"]}
        for exp in inspo["adapted_bullets"]["experiences"]:
            self.assertTrue(set(exp["bullets"]) <= set(pools[exp["id"]]))
        self.assertIn("Java", inspo["analysis"]["keywords"])
        self.assertTrue(inspo["letter"]["body"])

    def test_the_fallback_cv_compiles(self):
        from src.compiler import compile_cv
        inspo = build_inspo(self.offer, self.truth)
        with tempfile.TemporaryDirectory() as folder:
            path = compile_cv(self.truth, {**inspo["analysis"], "language": "fr"}, inspo["adapted_bullets"], folder)
            self.assertTrue(os.path.getsize(path) > 0)

    def test_a_refused_key_gives_an_actionable_reason(self):
        note_failure("Clé refusée par le fournisseur (403).")
        self.assertIn("LLM_API_KEY", failure_reason())


if __name__ == "__main__":
    unittest.main()
