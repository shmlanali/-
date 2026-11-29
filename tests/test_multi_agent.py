from shamlan_ai import brain
from shamlan_ai.advisors import Advice


class FakeMemory:
    def __init__(self):
        self.history = []
        self.experiences = []
        self.errors = []

    def remember_short(self, session, role, text):
        self.history.append((session, role, text))

    def retrieve_context(self, question, limit=8):
        return []

    def add_experience(self, name, outcome, details):
        self.experiences.append((name, outcome, details))

    def add_error(self, message, hint):
        self.errors.append((message, hint))


class FakeAdvisor:
    def __init__(self, name, answer):
        self.name, self.answer = name, answer

    def consult(self, question):
        return Advice(self.name, self.answer, [])


def test_multi_agent_uses_primary_model_to_synthesize(monkeypatch):
    memory = FakeMemory()
    monkeypatch.setattr(brain, "configured_advisors", lambda: [
        FakeAdvisor("research", "Evidence A"),
        FakeAdvisor("review", "Caveat B"),
    ])
    monkeypatch.setenv("SHAMLAN_LOCAL_MODEL", "primary-test")
    monkeypatch.setenv("SHAMLAN_LOCAL_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.delenv("SHAMLAN_PRIMARY_MODEL", raising=False)

    class FakePrimary:
        def __init__(self, base, model, api_key=""):
            assert model == "primary-test"

        def generate(self, question, context):
            assert "Evidence A" in context
            assert "Caveat B" in context
            return "Synthesized answer"

    monkeypatch.setattr(brain, "LocalModel", FakePrimary)
    result = brain.AnswerEngine(memory).answer("Question?")

    assert result["mode"] == "multi-agent"
    assert result["answer"] == "Synthesized answer"
    assert result["multi_agent"]["advisor_count"] == 2
    assert result["multi_agent"]["synthesis"] is True


def test_advisor_reports_are_fallback_when_primary_is_not_configured(monkeypatch):
    memory = FakeMemory()
    monkeypatch.setattr(brain, "configured_advisors", lambda: [
        FakeAdvisor("one", "First report"),
        FakeAdvisor("two", "Second report"),
    ])
    monkeypatch.delenv("SHAMLAN_LOCAL_MODEL", raising=False)
    monkeypatch.delenv("SHAMLAN_PRIMARY_MODEL", raising=False)

    result = brain.AnswerEngine(memory).answer("Question?")

    assert result["mode"] == "advisor-ensemble"
    assert "First report" in result["answer"]
    assert "Second report" in result["answer"]
    assert result["multi_agent"]["synthesis"] is False


def test_offline_core_when_no_model_or_advisors(monkeypatch):
    memory = FakeMemory()
    monkeypatch.setattr(brain, "configured_advisors", lambda: [])
    monkeypatch.delenv("SHAMLAN_LOCAL_MODEL", raising=False)
    monkeypatch.delenv("SHAMLAN_PRIMARY_MODEL", raising=False)

    result = brain.AnswerEngine(memory).answer("Question?")

    assert result["mode"] == "offline-core"
    assert result["multi_agent"]["advisor_count"] == 0
