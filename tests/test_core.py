import tempfile
import unittest
from pathlib import Path

from shamlan_ai.core import ShamlanCore
from shamlan_ai.memory import MemoryStore
from shamlan_ai.verification import assess_claim


class VerificationTests(unittest.TestCase):
    def test_no_sources_never_counts_as_verified(self):
        review = assess_claim("Claim", [])
        self.assertFalse(review.evidence_sufficient)
        self.assertLessEqual(review.confidence, 0.2)

    def test_conflict_reduces_confidence(self):
        review = assess_claim(
            "Claim", ["source-a", "source-b"],
            independent_sources=2, contains_contradiction=True
        )
        self.assertFalse(review.evidence_sufficient)
        self.assertLessEqual(review.confidence, 0.35)


class MemoryTests(unittest.TestCase):
    def test_candidate_requires_explicit_review(self):
        with tempfile.TemporaryDirectory() as folder:
            store = MemoryStore(Path(folder) / "memory.sqlite3")
            item_id = store.add_candidate(
                "Test", "Useful fact", ["https://example.org"],
                0.6, "useful"
            )
            self.assertEqual(len(store.pending()), 1)
            self.assertEqual(store.search(), [])
            store.review(item_id, approve=True)
            self.assertEqual(len(store.search()), 1)

    def test_owner_instruction_is_local_note(self):
        with tempfile.TemporaryDirectory() as folder:
            core = ShamlanCore(MemoryStore(Path(folder) / "memory.sqlite3"))
            response = core.owner_instruction("Remember my project goal")
            self.assertIn("لم يتم إرسال", response)


if __name__ == "__main__":
    unittest.main()
