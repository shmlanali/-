"""Explicit, bounded tools available to SHAMLAN tasks.

No shell, arbitrary Python, filesystem writes, or unrestricted network calls are exposed.
"""
from __future__ import annotations
import ast
import operator
from typing import Any

_BIN = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

def safe_calculate(expression: str) -> int | float:
    if len(expression) > 160:
        raise ValueError("expression too long")
    tree = ast.parse(expression, mode="eval")
    def visit(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression): return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 10**12: raise ValueError("number out of range")
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise ValueError("exponent out of range")
            result = _BIN[type(node.op)](left, right)
            if abs(result) > 10**15: raise ValueError("result out of range")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](visit(node.operand))
        raise ValueError("only numeric arithmetic is allowed")
    return visit(tree)

class TaskRouter:
    """Small explicit tool router; unknown tasks return None for model handling."""
    def __init__(self, core: Any):
        self.core = core

    def dispatch(self, text: str) -> dict[str, Any] | None:
        raw = text.strip()
        lower = raw.casefold()
        if lower.startswith(("/calc ", "احسب ", "احسب:")):
            expression = raw.split(" ", 1)[1] if " " in raw else raw.split(":", 1)[1]
            return {"tool":"calculator","ok":True,"expression":expression,
                    "result":safe_calculate(expression)}
        if lower in {"/status", "حالة النظام", "حاله النظام"}:
            return {"tool":"status","ok":True,"result":self.core.status()}
        if lower.startswith(("/memory ", "ذاكرة ")):
            query = raw.split(" ", 1)[1]
            return {"tool":"memory.search","ok":True,
                    "result":self.core.memory.retrieve_context(query, limit=20)}
        if lower.startswith(("/research ", "ابحث ")):
            query = raw.split(" ", 1)[1]
            from .research import ResearchEngine
            return {"tool":"research.search","ok":True,
                    "result":ResearchEngine(self.core.memory).search(query)}
        if lower.startswith(("نفذ مهمة ", "execute task ")):
            request = raw.split(" ", 2)[2].strip()
            from .workflows import WorkflowEngine
            engine = WorkflowEngine(self.core)
            proposal = engine.propose(request)
            if proposal.get("status") != "active":
                return {"tool":"workflow.propose","ok":True,"result":proposal}
            execution = engine.run(proposal["workflow"]["name"], request)
            return {"tool":"workflow.execute","ok":True,"proposal":proposal,"result":execution}
        if lower.startswith(("/run-skill ", "نفذ مهارة ")):
            command = raw[len("/run-skill "):] if lower.startswith("/run-skill ") else raw[len("نفذ مهارة "):]
            name, _, value = command.partition("|")
            from .workflows import WorkflowEngine
            return {"tool":"workflow.run","ok":True,
                    "result":WorkflowEngine(self.core).run(name.strip(),value.strip())}
        if lower.startswith(("/note ", "سجل توجيه ")):
            note = raw.split(" ", 1)[1]
            return {"tool":"owner.note","ok":True,"result":self.core.owner_instruction(note)}
        return None
