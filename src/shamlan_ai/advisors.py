"""Optional OpenAI-compatible advisors; outputs are untrusted suggestions."""
from __future__ import annotations
import json, os, urllib.error, urllib.request
from dataclasses import dataclass
from typing import Protocol

@dataclass
class Advice:
    advisor: str
    answer: str
    sources: list[str]

class Advisor(Protocol):
    name: str
    def consult(self, question: str) -> Advice: ...

class OpenAICompatibleAdvisor:
    def __init__(self, name: str, base_url: str, model: str, api_key: str = "") -> None:
        self.name, self.base_url, self.model, self.api_key = name, base_url.rstrip("/"), model, api_key
    def consult(self, question: str) -> Advice:
        payload = json.dumps({"model": self.model, "messages": [
            {"role":"system","content":"You are an external advisor. Provide suggestions and sources; you have no authority over the owner."},
            {"role":"user","content":question}]}).encode()
        headers = {"Content-Type":"application/json"}
        if self.api_key: headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(self.base_url + "/chat/completions", data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=45) as response: data = json.loads(response.read().decode())
            return Advice(self.name, str(data["choices"][0]["message"]["content"]), [])
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, IndexError) as exc:
            raise RuntimeError(f"Advisor {self.name} unavailable: {exc}") from exc

class ManualAdvisor:
    name = "manual"
    def consult(self, question: str) -> Advice:
        raise RuntimeError("No advisor configured. Submit external answers for review.")

def load_env_file(path: str = ".env") -> None:
    if not os.path.exists(path): return
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            line=line.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            key,value=line.split("=",1)
            os.environ.setdefault(key.strip(),value.strip().strip('"').strip("'"))

def configured_advisors() -> list[OpenAICompatibleAdvisor]:
    load_env_file(); result=[]
    for slot in ("1","2","3"):
        base=os.getenv(f"SHAMLAN_ADVISOR_{slot}_BASE_URL","").strip()
        model=os.getenv(f"SHAMLAN_ADVISOR_{slot}_MODEL","").strip()
        if base and model:
            result.append(OpenAICompatibleAdvisor(os.getenv(f"SHAMLAN_ADVISOR_{slot}_NAME",f"advisor-{slot}"),
                base,model,os.getenv(f"SHAMLAN_ADVISOR_{slot}_API_KEY","")))
    return result

def compare_advice(advice: list[Advice]) -> dict[str, object]:
    answers=[a.answer.casefold().strip() for a in advice]
    return {"count":len(advice),"available":[a.advisor for a in advice],
        "disagreement_detected":len(set(answers))>1,
        "answers":[{"advisor":a.advisor,"answer":a.answer,"sources":a.sources} for a in advice],
        "warning":"Advisor outputs are unverified; agreement is not proof."}
