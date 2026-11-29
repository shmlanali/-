"""Bilingual command interface (Arabic/English labels, stable English commands)."""
from __future__ import annotations
import argparse,json,shlex
from .core import ShamlanCore
from .advisors import configured_advisors,compare_advice
from .research import ResearchEngine
from .evaluation import run_tests,validate_candidate
from .evolution import apply_candidate

HELP="""Commands: ask <text> | research <text> | memory [query] | advisors [question]
status | evaluate | improve <candidate.py> | evolve <candidate.py> <extensions/target.py> | note <text> | pending | review <id> approve|reject | help | exit
الأوامر: اسأل، ابحث، ذاكرة، مستشارون، حالة، قيّم، حسّن، طوّر، توجيه، انتظار، راجع
"""
ALIASES={"اسأل":"ask","اسال":"ask","ابحث":"research","ذاكرة":"memory","مستشارون":"advisors",
         "حالة":"status","قيّم":"evaluate","قيم":"evaluate","حسّن":"improve","حسن":"improve",
         "طوّر":"evolve","طور":"evolve","توجيه":"note","انتظار":"pending","راجع":"review"}

def execute(core:ShamlanCore,parts:list[str])->str:
    if not parts:return ""
    cmd=ALIASES.get(parts[0].lower(),parts[0].lower()); arg=" ".join(parts[1:]).strip()
    if cmd=="help":return HELP
    if cmd=="ask":return json.dumps(core.ask(arg),ensure_ascii=False,indent=2)
    if cmd=="research":return json.dumps(ResearchEngine(core.memory).search(arg),ensure_ascii=False,indent=2)
    if cmd=="memory":return json.dumps(core.memory.search(arg),ensure_ascii=False,indent=2)
    if cmd=="advisors":
        advisors=configured_advisors()
        if not advisors:return "لا يوجد مستشار مهيأ. النواة تعمل دون مستشارين."
        responses=[]
        for advisor in advisors:
            try:responses.append(advisor.consult(arg))
            except RuntimeError as exc: print(str(exc))
        return json.dumps(compare_advice(responses),ensure_ascii=False,indent=2)
    if cmd=="status":return json.dumps(core.status(),ensure_ascii=False,indent=2)
    if cmd=="evaluate":return json.dumps(run_tests(),ensure_ascii=False,indent=2)
    if cmd=="improve":
        if not arg:return "حدد مسار ملف Python المرشح داخل المشروع."
        return json.dumps(validate_candidate(arg),ensure_ascii=False,indent=2)
    if cmd=="evolve":
        bits=parts[1:]
        if len(bits)!=2:return "الاستخدام: evolve candidate.py extensions/module.py — الاستبدال التلقائي محصور في extensions/."
        result=apply_candidate(bits[0],bits[1])
        core.memory.record_survival("extension",bits[1],"deployed" if result.get("applied") else "rejected",
            details={"result":result})
        return json.dumps(result,ensure_ascii=False,indent=2)
    if cmd=="note":return core.owner_instruction(arg)
    if cmd=="pending":return json.dumps(core.memory.pending(),ensure_ascii=False,indent=2)
    if cmd=="review":
        bits=arg.split()
        if len(bits)!=2 or bits[1] not in {"approve","reject"}:return "الاستخدام: review <id> approve|reject"
        core.memory.review(int(bits[0]),bits[1]=="approve");return "تم تسجيل قرار المراجعة."
    return "أمر غير معروف. اكتب help."

def main()->None:
    parser=argparse.ArgumentParser(prog="shamlan",add_help=False)
    parser.add_argument("command",nargs="*");args=parser.parse_args()
    core=ShamlanCore()
    if args.command:
        print(execute(core,args.command));return
    print("SHAMLAN AI 0.3.0 — عقل وذاكرة وتطور آمن | Type help")
    while True:
        try:line=input("shamlan> ").strip()
        except (EOFError,KeyboardInterrupt):print("\nإلى اللقاء.");break
        if line.lower() in {"exit","quit","خروج"}:break
        try:print(execute(core,shlex.split(line)))
        except Exception as exc:print(f"خطأ / Error: {type(exc).__name__}: {exc}")
