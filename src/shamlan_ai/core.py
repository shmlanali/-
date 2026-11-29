"""Central orchestration with concise audit traces."""
from __future__ import annotations
from .memory import MemoryStore
from .verification import assess_claim
from .agent import AnswerEngine
from .tools import TaskRouter
from .advisors import configured_advisors
from .learning import LearningMemory
from .advisors import load_env_file
from .brain import LocalModel
import os

class ShamlanCore:
    def __init__(self, memory: MemoryStore | None = None) -> None:
        load_env_file()
        self.memory = memory or MemoryStore()
        self.answer_engine = AnswerEngine(self.memory)

    def remember(self, category: str, key: str, value: str, confidence: float = 0.8) -> str:
        if not category.strip() or not key.strip() or not value.strip():
            raise ValueError("category, key, and value are required")
        self.memory.remember_semantic(category.strip(), key.strip(), value.strip(),
                                      confidence=confidence, source="explicit-owner-memory")
        return "تم حفظ المعلومة في الذاكرة الدلالية."

    def owner_instruction(self, instruction: str) -> str:
        text = instruction.strip()
        if not text: return "اكتب الأمر أولاً."
        self.memory.add_owner_note(text)
        return "تم تسجيل توجيهك محليًا. لا يُرسل إلى النماذج إلا إذا كان ضرورياً للإجابة."

    def plan(self, goal: str) -> list[dict[str, str]]:
        goal = goal.strip()
        if not goal: return []
        tasks = [
            {"task":"retrieve", "description":"استرجاع الذاكرة المعتمدة وسياق الجلسة"},
            {"task":"research", "description":"جمع مصادر أولية عند الحاجة"},
            {"task":"consult", "description":"استشارة النماذج الاختيارية ومقارنة النتائج"},
            {"task":"verify", "description":"تمييز الادعاءات غير المتحققة والمتعارضة"},
            {"task":"learn", "description":"تسجيل النتيجة والخطأ والتجربة"},
        ]
        self.memory.add_experience("goal plan", "created", {"goal":goal,"tasks":tasks})
        return tasks

    def ask(self, question: str, session_id: str = "default") -> dict[str, object]:
        if not question.strip(): raise ValueError("question cannot be empty")
        try:
            tool_result = TaskRouter(self).dispatch(question)
            if tool_result is not None:
                self.memory.remember_short(session_id, "user", question)
                self.memory.remember_short(session_id, "assistant", str(tool_result))
                self.memory.add_experience("tool executed", "success", {"tool":tool_result.get("tool")})
                return {"answer":tool_result, "mode":"tool-executed", "tasks":self.plan(question)}
            result = self.answer_engine.answer(question, session_id)
            result["tasks"] = self.plan(question)
            return result
        except Exception as exc:
            self.memory.add_error(f"{type(exc).__name__}: {exc}", "راجع سجل الخطأ وإعدادات النموذج ثم أعد المحاولة.")
            raise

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

    def doctor(self) -> dict[str, object]:
        checks: dict[str, object] = {}
        try:
            checks["sqlite"] = {"ok":True,"tables":len(self.memory.stats())}
        except Exception as exc:
            checks["sqlite"] = {"ok":False,"error":type(exc).__name__}
        cloud_model = os.getenv("SHAMLAN_PRIMARY_MODEL", "").strip()
        local_model = os.getenv("SHAMLAN_LOCAL_MODEL", "").strip()
        model = cloud_model or local_model
        advisors = configured_advisors()
        if model:
            try:
                if cloud_model:
                    base = os.getenv("SHAMLAN_PRIMARY_BASE_URL", "")
                    key = os.getenv("SHAMLAN_PRIMARY_API_KEY", "")
                else:
                    base = os.getenv("SHAMLAN_LOCAL_BASE_URL", "http://127.0.0.1:11434/v1")
                    key = ""
                LocalModel(base, model, timeout=8, api_key=key).generate("Reply with READY only.", "")
                checks["language_model"] = {"configured":True,"reachable":True,"model":model,
                                            "kind":"cloud-primary" if cloud_model else "local"}
            except Exception as exc:
                checks["language_model"] = {"configured":True,"reachable":False,"model":model,"error":type(exc).__name__}
        else:
            checks["language_model"] = {"configured":False,"reachable":False,"note":"Configure a cloud primary or local model."}
        checks["advisors"] = {"configured":len(advisors)}
        checks["web"] = {"host":os.getenv("SHAMLAN_WEB_HOST","127.0.0.1"),
                         "remote_token_configured":bool(os.getenv("SHAMLAN_WEB_TOKEN","").strip())}
        checks["workflow_engine"] = {"ok":True,"allowed_tools":5}
        return {"ok":bool(checks["sqlite"]["ok"]),"checks":checks,
                "next_step":None if model or advisors else "Configure a cloud primary model or at least one advisor endpoint."}

    def status(self) -> dict[str, object]:
        advisors = configured_advisors()
        learning = LearningMemory(self.memory.path).recall("", 100)
        return {
            "version":"0.6.0",
            "model_configured":bool(os.getenv("SHAMLAN_PRIMARY_MODEL", "").strip() or os.getenv("SHAMLAN_LOCAL_MODEL", "").strip()),
            "cloud_primary_configured":bool(os.getenv("SHAMLAN_PRIMARY_MODEL", "").strip()),
            "advisor_count":len(advisors),
            "active_skills":len(self.memory.search_skills(active_only=True, limit=1000)),
            "memory":self.memory.stats(),
            "learning":{"error_records":len(learning["errors"]),"survival_records":len(learning["survival"])},
            "available_tools":["calculator.evaluate","memory.search","research.search","status.read","owner.note","workflow.run","language.generate","workspace.read","workspace.list","workspace.create"],
            "policy":"owner-directed; external model outputs remain untrusted; workflow tools are allow-listed",
        }
