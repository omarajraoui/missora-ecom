import os
import tempfile
import unittest
from unittest import mock

from src import auto_cv
from src.tracker import record_sent_application


def offer(url, verdict, focus=1):
    return {"url": url, "verdict": verdict, "focus_rank": focus, "title": url, "days_ago": 1}


class AutoCvTest(unittest.TestCase):
    def test_off_without_a_light_provider(self):
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "none"}):
            self.assertIn("skipped", auto_cv.prepare_cvs([offer("a", "go")]))

    def test_only_offers_to_send_without_a_card_are_generated_and_failures_do_not_stop_the_rest(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"LLM_PROVIDER": "openai", "AUTO_CV": "1"}):
            record_sent_application("X", "Dev", "https://sent", db_path=os.path.join(folder, "applications.db"))
            calls = []

            def fake(job, data_dir):
                calls.append(job["url"])
                if job["url"] == "https://bad":
                    raise RuntimeError("boom")

            offers = [offer("https://sent", "go"), offer("https://ok", "go"), offer("https://bad", "prep"),
                      offer("https://skip", "skip"), offer("https://maybe", "maybe", 3)]
            result = auto_cv.prepare_cvs(offers, data_dir=folder, generate=fake, log=lambda _: None)
        self.assertEqual(sorted(calls), ["https://bad", "https://ok"])
        self.assertEqual((result["prepared"], result["failed"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
