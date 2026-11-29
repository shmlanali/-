"""Central orchestration. Internal decision traces are concise audit events, not hidden chain-of-thought."""
from __future__ import annotations
import uuid
from .memory import MemoryStore
from .verification import assess_claim

class ShamlanCore:
    def __init__(self, memory: MemoryStore | None = None) -> None:
        self.memory = memory or MemoryStore()

    def owner_instruction(self, instruction: str) -> str:
        text = instruction.strip()
        if not text: return "اكتب الأمر أولاً."
        self.memory.add_owner_note(text)
        return "تم تسجيل توجيهك محليًا. لم يتم إرسال محتواه إلى أي نموذج خارجي."

    def plan(self, goal: str) -> list[dict[str, str]]:
        goal = goal.strip()
        if not goal: return []
        # Transparent task decomposition template; no claim of autonomous execution.
        tasks = [{"task":"clarify", "description":"تحديد النتيجة المطلوبة ومعايير النجاح"},
                 {"task":"research", "description":"جمع مصادر أولية ومستقلة قابلة للتتبع"},
                 {"task":"verify", "description":"مقارنة الأدلة ورصد التناقضات"},
                 {"task":"decide", "description":"عرض الخيارات والقيود على المالك"},
                 {"task":"record", "description":"حفظ النتائج بعد المراجعة والموافقة"}]
        self.memory.add_experience("goal plan", "created", {"goal":goal,"tasks":tasks})
        return tasks

    def ask(self, question: str, session_id: str = "default") -> dict[str, object]:
        if not question.strip(): raise ValueError("question cannot be empty")
        self.memory.remember_short(session_id, "user", question)
        tasks = self.plan(question)
        return {"answer":"النواة المحلية جاهزة. لا يوجد نموذج لغوي محلي مهيأ؛ استخدم research أو advisors لجمع مدخلات، ثم تحقق منها قبل اعتمادها.",
                "tasks":tasks,"session_id":session_id,"mode":"offline-core"}

    def submit_knowledge(self, title: str, content: str, sources: list[str],
        independent_sources: int = 0, directly_tested: bool = False,
        contradiction: bool = False, evidence_for: list[str] | None = None,
        evidence_against: list[str] | None = None) -> tuple[int, float, list[str]]:
        review = assess_claim(content, sources, independent_sources=independent_sources,
            directly_tested=directly_tested, contains_contradiction=contradiction,
            evidence_for=evidence_for, evidence_against=evidence_against)
        item_id = self.memory.add_candidate(title, content, sources, review.confidence,
            "useful" if review.useful else "unclear", evidence_for, evidence_against)
        if review.status == "conflicted": self.memory.set_conflicted(item_id)
        return item_id, review.confidence, review.reasons

    def status(self) -> dict[str, object]:
        return {"version":"0.2.0","memory":self.memory.stats(),
                "policy":"advisor outputs are untrusted; explicit review required"}
