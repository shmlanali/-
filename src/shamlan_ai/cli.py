"""Bilingual command interface."""
from __future__ import annotations
import argparse,json,shlex
from .core import ShamlanCore
from .advisors import configured_advisors,compare_advice
from .research import ResearchEngine
from .evaluation import run_tests,validate_candidate
from .learning import LearningMemory
from .evolution import apply_candidate, restore_extension
from .workflows import WorkflowEngine
from .local_models import list_local_models, install_model, activate_model

HELP="""Commands: ask <text> | research <text> | memory [query] | advisors [question]
models | install-model <model-id> | use-model <model-id>\nstatus | doctor | evaluate | improve <file.py> | evolve <candidate.py> <extensions/target.py> | rollback-extension <data/evolution_backups/file.bak> <extensions/target.py>
tool < /calc expression | /research query | /memory query | /status | /note text >\nerrors [query] | survival [query] | skills [query] | learn-skill name | description | procedure
remember category | key | value | skill-review <id> approve|reject | skill-rollback <name> | skill-history <name> | learn-task <request> | run-skill <name> | remember category | key | value | note <text> | pending | review <id> approve|reject | help | exit
الأوامر: اسأل، ابحث، ذاكرة، مستشارون، حالة، قيّم، حسّن، طوّر، أخطاء، نجاة، توجيه، انتظار، راجع
"""
ALIASES={"اسأل":"ask","اسال":"ask","ابحث":"research","ذاكرة":"memory","مستشارون":"advisors",
         "حالة":"status","فحص":"doctor","أداة":"tool","اداة":"tool","قيّم":"evaluate","قيم":"evaluate","حسّن":"improve","حسن":"improve",
         "طوّر":"evolve","طور":"evolve","أخطاء":"errors","اخطاء":"errors","نجاة":"survival",
         "نجاه":"survival","مهارات":"skills","تعلم-مهارة":"learn-skill","راجع-مهارة":"skill-review","تعلم-مهمة":"learn-task","نفذ-مهارة":"run-skill","تراجع-مهارة":"skill-rollback","سجل-مهارة":"skill-history","توجيه":"note","تذكر":"remember","انتظار":"pending","راجع":"review"}

def execute(core:ShamlanCore,parts:list[str])->str:
    if not parts:return ""
    cmd=ALIASES.get(parts[0].lower(),parts[0].lower()); arg=" ".join(parts[1:]).strip()
    learning=LearningMemory(core.memory.path)
    if cmd=="help":return HELP
    if cmd=="ask":return json.dumps(core.ask(arg),ensure_ascii=False,indent=2)
    if cmd=="tool":return json.dumps(core.ask(arg),ensure_ascii=False,indent=2)
    if cmd=="research":return json.dumps(ResearchEngine(core.memory).search(arg),ensure_ascii=False,indent=2)
    if cmd=="memory":
        return json.dumps({
            "verified_knowledge": core.memory.search(arg),
            "retrieved_multilayer_memory": core.memory.retrieve_context(arg, limit=20),
            "recent_session": core.memory.short_history("default", 12),
            "learning_memory": learning.recall(arg, 10),
            "counts": core.memory.stats(),
        },ensure_ascii=False,indent=2)
    if cmd=="advisors":
        advisors=configured_advisors()
        if not advisors:return "لا يوجد مستشار مهيأ. النواة تعمل دون مستشارين."
        responses=[]
        for advisor in advisors:
            try:responses.append(advisor.consult(arg))
            except RuntimeError as exc: print(str(exc))
        return json.dumps(compare_advice(responses),ensure_ascii=False,indent=2)
    if cmd=="models":return json.dumps(list_local_models(),ensure_ascii=False,indent=2)
    if cmd=="install-model":return json.dumps(install_model(arg),ensure_ascii=False,indent=2)
    if cmd=="use-model":return json.dumps(activate_model(arg),ensure_ascii=False,indent=2)
    if cmd=="status":return json.dumps(core.status(),ensure_ascii=False,indent=2)
    if cmd=="doctor":return json.dumps(core.doctor(),ensure_ascii=False,indent=2)
    if cmd=="evaluate":return json.dumps(run_tests(),ensure_ascii=False,indent=2)
    if cmd=="improve":
        if not arg:return "حدد ملف Python مرشحاً داخل المشروع."
        return json.dumps(validate_candidate(arg),ensure_ascii=False,indent=2)
    if cmd=="rollback-extension":
        bits=shlex.split(arg)
        if len(bits)!=2:return "الاستخدام: rollback-extension <data/evolution_backups/file.bak> <extensions/target.py>"
        result=restore_extension(bits[0],bits[1])
        learning.record_survival("extension:"+bits[1],"restored" if result.get("restored") else "restore_rejected",result)
        core.memory.record_survival("extension",bits[1],"restored" if result.get("restored") else "restore_rejected",details=result)
        return json.dumps(result,ensure_ascii=False,indent=2)
    if cmd=="evolve":
        bits=shlex.split(arg)
        if len(bits)!=2:return "الاستخدام: evolve <candidate.py> <extensions/target.py> — الاستبدال محمي ويشترط اجتياز الاختبارات."
        result=apply_candidate(bits[0],bits[1])
        outcome="deployed" if result.get("applied") else ("rolled_back" if result.get("rolled_back") else "rejected")
        learning.record_survival("extension:"+bits[1],outcome,result)
        core.memory.record_survival("extension",bits[1],outcome,details=result)
        return json.dumps(result,ensure_ascii=False,indent=2)
    if cmd=="errors":return json.dumps(learning.recall(arg).get("errors",[]),ensure_ascii=False,indent=2)
    if cmd=="survival":return json.dumps(learning.recall(arg).get("survival",[]),ensure_ascii=False,indent=2)
    if cmd=="skills":return json.dumps(core.memory.search_skills(arg,active_only=False),ensure_ascii=False,indent=2)
    if cmd=="learn-skill":
        fields=[x.strip() for x in arg.split("|",2)]
        if len(fields)!=3 or not all(fields):return "الاستخدام: learn-skill الاسم | الوصف | خطوات الإجراء"
        skill_id=core.memory.add_skill(fields[0],fields[1],fields[2])
        return f"تم حفظ المهارة كمرشح رقم {skill_id}. اعتمدها عبر skill-review {skill_id} approve."
    if cmd=="skill-review":
        bits=arg.split()
        if len(bits)!=2 or bits[1] not in {"approve","reject"}:return "الاستخدام: skill-review <id> approve|reject"
        core.memory.review_skill(int(bits[0]),bits[1]=="approve")
        return "تم تسجيل قرار مراجعة المهارة."
    if cmd=="skill-rollback":
        core.memory.rollback_skill(arg)
        return "تمت استعادة آخر نسخة سابقة من المهارة."
    if cmd=="skill-history":
        return json.dumps(core.memory.skill_history(arg),ensure_ascii=False,indent=2)
    if cmd=="learn-task":
        if not arg:return "صف المهمة التي تريد أن يتعلم SHAMLAN تنفيذها."
        return json.dumps(WorkflowEngine(core).propose(arg),ensure_ascii=False,indent=2)
    if cmd=="run-skill":
        bits=arg.split("|",1)
        return json.dumps(WorkflowEngine(core).run(bits[0].strip(),bits[1].strip() if len(bits)>1 else ""),ensure_ascii=False,indent=2)
    if cmd=="remember":
        fields=[x.strip() for x in arg.split("|",2)]
        if len(fields)!=3:return "الاستخدام: remember category | key | value"
        return core.remember(*fields)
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
    print("SHAMLAN AI 0.6.0 — مساعد بحث وذاكرة وتطوير مضبوط | Type help")
    while True:
        try:line=input("shamlan> ").strip()
        except (EOFError,KeyboardInterrupt):print("\nإلى اللقاء.");break
        if line.lower() in {"exit","quit","خروج"}:break
        try:print(execute(core,shlex.split(line)))
        except Exception as exc:print(f"خطأ / Error: {type(exc).__name__}: {exc}")
