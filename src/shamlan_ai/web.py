"""Minimal standard-library web interface; loopback-only by default."""
from __future__ import annotations
import json,os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse
from .core import ShamlanCore
from .research import ResearchEngine
from .learning import LearningMemory
from .workflows import WorkflowEngine
from .advisors import load_env_file

PAGE="""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SHAMLAN AI</title>
<style>*{box-sizing:border-box}body{margin:0;background:#131314;color:#e3e3e3;font:16px system-ui;display:flex;min-height:100vh;justify-content:center}.app{width:min(850px,94%);padding:8vh 0}.brand{font-size:38px;font-weight:650;background:linear-gradient(90deg,#8ab4f8,#c58af9);color:transparent;background-clip:text}.sub{color:#aaa;margin:12px 0 38px}.panel{background:#1e1f20;border:1px solid #333;border-radius:26px;padding:18px}textarea{width:100%;background:transparent;color:#eee;border:0;resize:vertical;min-height:90px;font:inherit;outline:0}button{background:#a8c7fa;color:#172033;border:0;border-radius:20px;padding:11px 22px;font-weight:650;cursor:pointer}.actions{display:flex;gap:10px;justify-content:flex-start;flex-wrap:wrap}.result{white-space:pre-wrap;line-height:1.8;margin-top:22px;color:#ddd}.hint{color:#999;font-size:13px;margin-top:24px}</style>
<div class="app"><div class="brand">مرحباً، أنا SHAMLAN AI</div><div class="sub">عقل محلي اختياري + ذاكرة متعددة الطبقات + بحث موثق. المستشارون مصادر اقتراح وليسو سلطة اعتماد.</div>
<div class="panel"><textarea id="q" placeholder="اكتب سؤالك أو هدفك هنا..."></textarea><div class="actions"><button onclick="send('ask')">اسأل</button><button onclick="send('research')">ابحث في المصادر</button><button onclick="send('status')">حالة النظام</button><button onclick="send('doctor')">فحص النظام</button><button onclick="send('memory')">الذاكرة</button><button onclick="send('tool')">نفّذ أداة</button><button onclick="send('learn')">تعلّم مهمة</button><button onclick="send('run')">شغّل سير عمل</button><button onclick="send('remember')">احفظ في الذاكرة</button><button onclick="send('history')">تاريخ المهارة</button><button onclick="send('rollback')">تراجع عن تطوير المهارة</button></div></div><div id="out" class="result"></div><div class="hint">لا تُرسل مفاتيح أو أسرار إلى المستشارين. لا تُعتمد المعلومات تلقائياً.</div></div>
<script>async function send(action){let q=document.getElementById('q').value;let out=document.getElementById('out');out.textContent='جارٍ التنفيذ...';try{let r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:q})});let d=await r.json();out.textContent=JSON.stringify(d,null,2)}catch(e){out.textContent='تعذر الاتصال بالنواة: '+e}}</script></html>"""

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
                     "/api/learn","/api/run","/api/remember","/api/rollback","/api/history","/api/doctor"}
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
                if self.path in {"/api/ask","/api/tool"}:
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
