import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shamlan_ai.settings import save_model_settings


class ModelSettingsTests(unittest.TestCase):
    def test_saves_advisor_without_returning_api_key(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            path = Path(folder) / ".env"
            result = save_model_settings({
                "SHAMLAN_ADVISOR_1_NAME": "Gemini",
                "SHAMLAN_ADVISOR_1_BASE_URL": "https://example.test/v1",
                "SHAMLAN_ADVISOR_1_MODEL": "model-x",
                "SHAMLAN_ADVISOR_1_API_KEY": "secret-value",
            }, path)
            self.assertTrue(result["saved"])
            self.assertNotIn("secret-value", str(result))
            self.assertIn("secret-value", path.read_text())
            self.assertEqual(os.environ["SHAMLAN_ADVISOR_1_API_KEY"], "secret-value")

    def test_rejects_incomplete_advisor(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                save_model_settings({"SHAMLAN_ADVISOR_1_BASE_URL": "https://example.test/v1"}, Path(folder) / ".env")

    def test_rejects_unsafe_url(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                save_model_settings({
                    "SHAMLAN_LOCAL_BASE_URL": "file:///etc/passwd",
                    "SHAMLAN_LOCAL_MODEL": "model-x",
                }, Path(folder) / ".env")


if __name__ == "__main__":
    unittest.main()
