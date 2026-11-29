import unittest
from unittest.mock import patch, Mock

from shamlan_ai import local_models


class LocalModelManagerTests(unittest.TestCase):
    def test_unknown_model_is_rejected_without_running_command(self):
        with patch.object(local_models.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                local_models.install_model("unlisted/model")
            run.assert_not_called()

    def test_catalog_contains_small_offline_choices(self):
        self.assertIn("qwen3.5:0.8b", local_models.MODEL_CATALOG)
        self.assertIn("qwen3.5:4b", local_models.MODEL_CATALOG)

    def test_list_reports_missing_ollama(self):
        with patch.object(local_models.shutil, "which", return_value=None):
            result = local_models.list_local_models()
        self.assertFalse(result["ollama_installed"])
        self.assertEqual(result["installed"], [])


if __name__ == "__main__":
    unittest.main()
