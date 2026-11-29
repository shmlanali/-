"""Central SHAMLAN core: owner requests, advisor intake, and memory review."""

from __future__ import annotations

from .memory import MemoryStore
from .verification import assess_claim


class ShamlanCore:
    def __init__(self, memory: MemoryStore | None = None) -> None:
        self.memory = memory or MemoryStore()

    def owner_instruction(self, instruction: str) -> str:
        text = instruction.strip()
        if not text:
            return "اكتب الأمر أولاً."
        self.memory.add_owner_note(text)
        return "تم تسجيل توجيهك محليًا. لم يتم إرسال محتواه إلى أي نموذج خارجي."

    def submit_knowledge(
        self, title: str, content: str, sources: list[str],
        independent_sources: int = 0, directly_tested: bool = False,
        contradiction: bool = False
    ) -> tuple[int, float, list[str]]:
        review = assess_claim(
            content, sources,
            independent_sources=independent_sources,
            directly_tested=directly_tested,
            contains_contradiction=contradiction,
        )
        item_id = self.memory.add_candidate(
            title, content, sources, review.confidence,
            "useful" if review.useful else "unclear",
        )
        return item_id, review.confidence, review.reasons
