import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shamlan_ai.brain import AnswerEngine
from shamlan_ai.evolution import apply_candidate
from shamlan_ai.memory import MemoryStore

class ExtendedMemoryTests(unittest.TestCase):
    def test_semantic_memory_and_retrieval(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            memory.remember_semantic("preference", "language", "Arabic", .9)
            items = memory.retrieve_context("language")
            self.assertTrue(any("Arabic" in item["text"] for item in items))
            self.assertIn("semantic_memory", memory.stats())

    def test_survival_and_error_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            error_id = memory.add_error("server down")
            memory.resolve_error(error_id, "restart service")
            memory.record_survival("core", "0.3", "healthy")
            self.assertTrue(any("restart service" in item["text"] for item in memory.retrieve_context("server")))
            self.assertEqual(memory.stats()["survival_memory"], 1)

class BrainTests(unittest.TestCase):
    def test_no_model_is_explicit_and_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL": ""}):
                result = AnswerEngine(memory).answer("test question", "test-session")
            self.assertEqual(result["mode"], "offline-core")
            self.assertEqual(len(memory.short_history("test-session")), 2)

class EvolutionTests(unittest.TestCase):
    def test_core_replacement_is_forbidden(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.py"
            candidate.write_text("VALUE = 2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                apply_candidate(candidate, "src/shamlan_ai/core.py", root)

if __name__ == "__main__":
    unittest.main()
