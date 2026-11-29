"""Minimal standard-library web interface; loopback-only by default."""
from __future__ import annotations
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .core import ShamlanCore
from .research import ResearchEngine
from .learning import LearningMemory
from .workflows import WorkflowEngine
from .advisors import load_env_file, configured_advisors
from .brain import LocalModel
from .settings import save_model_settings
from .local_models import list_local_models, install_model, activate_model

PAGE="""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SHAMLAN AI</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#131314;color:#e3e3e3;font:16px system-ui;display:flex;min-height:100vh;justify-content:center}
.app{width:min(900px,94%);padding:5vh 0}.brand{font-size:36px;font-weight:650;background:linear-gradient(90deg,#8ab4f8,#c58af9);color:transparent;background-clip:text}
.sub{color:#aaa;margin:10px 0 26px}.panel{background:#1e1f20;border:1px solid #333;border-radius:22px;padding:18px;margin:14px 0}
textarea,input{width:100%;background:#171819;color:#eee;border:1px solid #444;border-radius:10px;padding:11px;margin:5px 0 12px;font:inherit}
textarea{resize:vertical;min-height:90px;border:0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
button{background:#a8c7fa;color:#172033;border:0;border-radius:18px;padding:11px 18px;font-weight:650;cursor:pointer;margin:4px}
.actions{display:flex;gap:8px;flex-wrap:wrap}.result{white-space:pre-wrap;line-height:1.8;margin-top:18px;color:#ddd;overflow-wrap:anywhere}
.hint{color:#aaa;font-size:13px;margin:8px 0}.section{font-weight:700;margin:8px 0 14px}
</style>
<div class="app"><div class="brand">مرحباً، أنا SHAMLAN AI</div><div class="sub">ذاكرة متعددة الطبقات، بحث موثق، ونماذج استشارية قابلة للربط.</div>
<div class="panel"><div class="section">مكتبة الذكاء المحلي — يعمل بعد التنزيل دون إنترنت</div>
<p class="hint">نزّل أوزان النموذج مرة واحدة أثناء توفر الإنترنت. بعد اكتمال التنزيل يعمل النموذج محلياً عبر Ollama دون API أو اتصال خارجي. الأوزان تحفظ في مخزن Ollama خارج GitHub ولا تُضاف إلى المستودع.</p>
<div class="actions"><button onclick="loadLocalModels()">عرض النماذج المثبتة والمتاحة</button></div>
<div class="grid"><label>اختر نموذجاً محلياً<select id="model_choice"><option value="qwen3.5:4b">Qwen 3.5 4B — متوازن (نحو 3.3 GB)</option><option value="qwen3.5:0.8b">Qwen 3.5 0.8B — خفيف (نحو 1.2 GB)</option><option value="qwen3.5:2b">Qwen 3.5 2B — خفيف (نحو 2.7 GB)</option><option value="qwen3.5:9b">Qwen 3.5 9B — أقوى (نحو 6.6 GB)</option><option value="qwen3.5:27b">Qwen 3.5 27B — للأجهزة القوية (نحو 17 GB)</option><option value="deepseek-r1:1.5b">DeepSeek R1 1.5B — استدلال خفيف (1.1 GB)</option><option value="deepseek-r1:7b">DeepSeek R1 7B — استدلال متوسط (4.7 GB)</option><option value="gemma4:e2b">Gemma 4 E2B — متعدد الوسائط (4.6–7.5 GB)</option><option value="gemma4:12b">Gemma 4 12B — متعدد الوسائط (7.7–8 GB)</option><option value="gpt-oss:20b">OpenAI gpt-oss 20B — استدلال (14 GB)</option><option value="qwen3-coder:30b">Qwen3 Coder 30B — برمجة (19 GB)</option></select></label></div>
<div class="actions"><button onclick="installLocalModel()">تنزيل النموذج</button><button onclick="activateLocalModel()">اعتماد النموذج في SHAMLAN</button></div>
<div class="hint">يجب تثبيت Ollama وتشغيله أولاً. التنزيل يحتاج إنترنت ومساحة تخزين؛ لا تختَر نموذجاً أكبر من ذاكرة بيئة التشغيل.</div></div>
<div class="panel"><div class="section">إعداد النماذج والاتصال</div>
<p class="hint">أدخل بيانات مزود متوافق مع OpenAI API. عنوان Base URL عادة ينتهي بـ /v1. تحفظ المفاتيح في ملف .env المحلي المستثنى من Git، ولا تظهر في نتائج الفحص.</p>
<div class="section">النموذج المحلي (اختياري)</div>
<div class="grid"><label>عنوان النموذج المحلي<input id="local_base" placeholder="http://127.0.0.1:11434/v1"></label><label>اسم النموذج المحلي<input id="local_model" placeholder="qwen2.5:7b"></label></div>
<div class="section">العقل السحابي الرئيسي — يصوغ الإجابة النهائية</div>
<div class="grid"><label>عنوان Base URL<input id="primary_base" placeholder="https://provider.example/v1"></label><label>اسم النموذج<input id="primary_model" placeholder="اسم النموذج الرئيسي"></label><label>مفتاح API<input id="primary_key" type="password" autocomplete="new-password" placeholder="مفتاح المزود"></label></div>
<div class="section">المستشارون (حتى 3، يعملون بالتوازي)</div>
<div class="grid">
<div><b>المستشار 1</b><input id="a1_name" placeholder="اسم المزود - مثلاً Gemini"><input id="a1_base" placeholder="https://API-BASE/v1"><input id="a1_model" placeholder="اسم النموذج"><input id="a1_key" type="password" autocomplete="new-password" placeholder="مفتاح API"></div>
<div><b>المستشار 2</b><input id="a2_name" placeholder="اسم المزود - مثلاً OpenAI"><input id="a2_base" placeholder="https://API-BASE/v1"><input id="a2_model" placeholder="اسم النموذج"><input id="a2_key" type="password" autocomplete="new-password" placeholder="مفتاح API"></div>
<div><b>المستشار 3</b><input id="a3_name" placeholder="اسم المزود - مثلاً DeepSeek"><input id="a3_base" placeholder="https://API-BASE/v1"><input id="a3_model" placeholder="اسم النموذج"><input id="a3_key" type="password" autocomplete="new-password" placeholder="مفتاح API"></div>
</div>
<div class="actions"><button onclick="configure()">حفظ الإعدادات محلياً</button><button onclick="testModels()">اختبار اتصال النماذج</button><button onclick="send('doctor')">فحص النظام</button></div>
<div class="hint">المفاتيح لا تُرفع إلى GitHub. اترك خانة المفتاح فارغة للاحتفاظ بالمفتاح المحفوظ سابقاً. لا تشارك رابط الواجهة مع الآخرين.</div>
</div>
<div class="panel"><textarea id="q" placeholder="اكتب سؤالك أو هدفك هنا..."></textarea><div class="actions">
<button onclick="send('ask')">اسأل</button><button onclick="send('research')">ابحث في المصادر</button><button onclick="send('status')">حالة النظام</button><button onclick="send('memory')">الذاكرة</button><button onclick="send('tool')">نفّذ أداة</button><button onclick="send('learn')">تعلّم مهمة</button><button onclick="send('run')">شغّل سير عمل</button><button onclick="send('remember')">احفظ في الذاكرة</button><button onclick="send('history')">تاريخ المهارة</button><button onclick="send('rollback')">تراجع عن تطوير المهارة</button></div></div>
<div id="out" class="result"></div><div class="hint">مخرجات النماذج الاستشارية اقتراحات غير متحققة؛ لا تُعتمد كحقائق تلقائياً.</div></div>
<script>
async function post(path,payload={}){let token=sessionStorage.getItem('shamlan_token');if(!token){token=prompt('أدخل رمز دخول SHAMLAN الذي ضبطته في لوحة الاستضافة:');if(!token)throw new Error('يلزم رمز الدخول');sessionStorage.setItem('shamlan_token',token)}let r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify(payload)});if(r.status===401){sessionStorage.removeItem('shamlan_token');throw new Error('رمز الدخول غير صحيح؛ أعد المحاولة')}const d=await r.json();if(!r.ok)throw new Error(d.error||'Request failed');return d}
function show(d){document.getElementById('out').textContent=JSON.stringify(d,null,2)}
async function send(action){const out=document.getElementById('out');out.textContent='جارٍ التنفيذ...';try{show(await post(action,{text:document.getElementById('q').value}))}catch(e){out.textContent='خطأ: '+e.message}}
async function configure(){const out=document.getElementById('out');out.textContent='جارٍ حفظ الإعدادات محلياً...';const s={SHAMLAN_LOCAL_BASE_URL:local_base.value,SHAMLAN_LOCAL_MODEL:local_model.value,SHAMLAN_PRIMARY_BASE_URL:primary_base.value,SHAMLAN_PRIMARY_MODEL:primary_model.value,SHAMLAN_PRIMARY_API_KEY:primary_key.value};
for(let i=1;i<=3;i++){s['SHAMLAN_ADVISOR_'+i+'_NAME']=document.getElementById('a'+i+'_name').value;s['SHAMLAN_ADVISOR_'+i+'_BASE_URL']=document.getElementById('a'+i+'_base').value;s['SHAMLAN_ADVISOR_'+i+'_MODEL']=document.getElementById('a'+i+'_model').value;s['SHAMLAN_ADVISOR_'+i+'_API_KEY']=document.getElementById('a'+i+'_key').value}
try{show(await post('configure',s));primary_key.value='';for(let i=1;i<=3;i++)document.getElementById('a'+i+'_key').value=''}catch(e){out.textContent='تعذر الحفظ: '+e.message}}
async function testModels(){const out=document.getElementById('out');out.textContent='جارٍ اختبار الاتصال...';try{show(await post('test-models'))}catch(e){out.textContent='فشل الاختبار: '+e.message}}
async function loadLocalModels(){const out=document.getElementById('out');out.textContent='جارٍ فحص Ollama والنماذج...';try{show(await post('models'))}catch(e){out.textContent='تعذر الفحص: '+e.message}}
async function installLocalModel(){const out=document.getElementById('out');const model=document.getElementById('model_choice').value;out.textContent='جارٍ تنزيل '+model+'؛ اترك الصفحة مفتوحة حتى يكتمل التنزيل...';try{show(await post('models/install',{text:model}))}catch(e){out.textContent='فشل التنزيل: '+e.message}}
async function activateLocalModel(){const out=document.getElementById('out');const model=document.getElementById('model_choice').value;out.textContent='جارٍ اعتماد '+model+' كنموذج SHAMLAN المحلي...';try{show(await post('models/activate',{text:model}))}catch(e){out.textContent='تعذر الاعتماد: '+e.message}}
</script></html>"""

def create_server(host: str = "127.0.0.1", port: int = 8080,
                  core: ShamlanCore | None = None, token: str = "") -> ThreadingHTTPServer:
    if host not in {"127.0.0.1","localhost","::1"} and not token:
        raise RuntimeError("Remote web binding requires SHAMLAN_WEB_TOKEN; use localhost for local-only access.")
    app_core = core or ShamlanCore()
    class Handler(BaseHTTPRequestHandler):
        def _send(self,status:int,payload:bytes,kind:str)->None:
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(payload)
        def do_GET(self)->None:
            if self.path=="/":
                self._send(200,PAGE.encode(),"text/html; charset=utf-8")
            else:
                self._send(404,b"not found","text/plain")
        def do_POST(self)->None:
            if host not in {"127.0.0.1","localhost","::1"} and self.headers.get("Authorization") != "Bearer " + token:
                self._send(401,b"unauthorized","text/plain")
                return
            allowed={"/api/ask","/api/research","/api/status","/api/memory","/api/tool",
                     "/api/learn","/api/run","/api/remember","/api/rollback","/api/history","/api/doctor",
                     "/api/configure","/api/test-models","/api/models","/api/models/install","/api/models/activate"}
            if self.path not in allowed:
                self._send(404,b'{"error":"not found"}',"application/json")
                return
            try:
                if "application/json" not in self.headers.get("Content-Type",""):
                    raise ValueError("Content-Type must be application/json")
                length=int(self.headers.get("Content-Length","0"))
                if length < 0 or length > 20000:
                    raise ValueError("request size out of range")
                body=json.loads(self.rfile.read(length) or b"{}")
                text=body.get("text","")
                if not isinstance(text,str):
                    raise ValueError("text must be string")
                if self.path=="/api/models":
                    result=list_local_models()
                elif self.path=="/api/models/install":
                    result=install_model(text)
                elif self.path=="/api/models/activate":
                    result=activate_model(text)
                elif self.path=="/api/configure":
                    result=save_model_settings(body)
                elif self.path=="/api/test-models":
                    results=[]
                    primary_model=os.getenv("SHAMLAN_PRIMARY_MODEL","").strip()
                    if primary_model:
                        try:
                            LocalModel(os.getenv("SHAMLAN_PRIMARY_BASE_URL",""),primary_model,timeout=12,api_key=os.getenv("SHAMLAN_PRIMARY_API_KEY","")).generate("Reply with READY only.","")
                            results.append({"name":"cloud-primary","ok":True})
                        except Exception as exc:
                            results.append({"name":"cloud-primary","ok":False,"error":type(exc).__name__})
                    for advisor in configured_advisors():
                        try:
                            advisor.consult("Reply with READY only.")
                            results.append({"name":advisor.name,"ok":True})
                        except Exception as exc:
                            results.append({"name":advisor.name,"ok":False,"error":type(exc).__name__})
                    local_model=os.getenv("SHAMLAN_LOCAL_MODEL","").strip()
                    if local_model:
                        try:
                            LocalModel(os.getenv("SHAMLAN_LOCAL_BASE_URL","http://127.0.0.1:11434/v1"),local_model,timeout=8).generate("Reply with READY only.","")
                            results.append({"name":"local-model","ok":True})
                        except Exception as exc:
                            results.append({"name":"local-model","ok":False,"error":type(exc).__name__})
                    result={"results":results,"configured":len(results),"ok":bool(results) and all(x["ok"] for x in results)}
                elif self.path in {"/api/ask","/api/tool"}:
                    result=app_core.ask(text)
                elif self.path=="/api/remember":
                    fields=[x.strip() for x in text.split("|",2)]
                    if len(fields)!=3: raise ValueError("Use category | key | value")
                    result={"message":app_core.remember(*fields)}
                elif self.path=="/api/learn":
                    result=WorkflowEngine(app_core).propose(text)
                elif self.path=="/api/run":
                    name,_,value=text.partition("|")
                    result=WorkflowEngine(app_core).run(name.strip(),value.strip())
                elif self.path=="/api/rollback":
                    app_core.memory.rollback_skill(text.strip())
                    result={"ok":True,"message":"previous workflow version restored"}
                elif self.path=="/api/history":
                    result=app_core.memory.skill_history(text.strip())
                elif self.path=="/api/research":
                    result=ResearchEngine(app_core.memory).search(text)
                elif self.path=="/api/memory":
                    result={"verified":app_core.memory.search(text),
                            "context":app_core.memory.retrieve_context(text,limit=20),
                            "recent_session":app_core.memory.short_history("default",12),
                            "learning":LearningMemory(app_core.memory.path).recall(text,10),
                            "counts":app_core.memory.stats()}
                elif self.path=="/api/doctor":
                    result=app_core.doctor()
                else:
                    result=app_core.status()
                self._send(200,json.dumps(result,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except Exception as exc:
                self._send(400,json.dumps({"error":str(exc)}).encode(),"application/json; charset=utf-8")
        def log_message(self,format,*args): pass
    return ThreadingHTTPServer((host,port),Handler)

def serve(host:str|None=None,port:int|None=None)->None:
    load_env_file()
    host=host or os.getenv("SHAMLAN_WEB_HOST","127.0.0.1")
    port=port or int(os.getenv("SHAMLAN_WEB_PORT","8080"))
    token=os.getenv("SHAMLAN_WEB_TOKEN","").strip()
    server=create_server(host,port,token=token)
    print(f"SHAMLAN AI web: http://{host}:{port}")
    server.serve_forever()
