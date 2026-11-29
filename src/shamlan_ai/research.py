"""Open-access research connectors with partial/offline failure handling."""
from __future__ import annotations
import json, re, urllib.parse, urllib.request
from typing import Any

class ResearchEngine:
    ENDPOINTS={"wikipedia":"https://en.wikipedia.org/w/api.php",
      "crossref":"https://api.crossref.org/works","openalex":"https://api.openalex.org/works",
      "arxiv":"https://export.arxiv.org/api/query","github":"https://api.github.com/search/repositories"}
    def __init__(self,memory:Any=None,timeout:int=12)->None:self.memory,self.timeout=memory,timeout
    def _get(self,url:str)->Any:
        req=urllib.request.Request(url,headers={"User-Agent":"SHAMLAN-AI/0.2 (open research)"})
        with urllib.request.urlopen(req,timeout=self.timeout) as r: raw=r.read()
        if any(host in url for host in ("wikipedia.org","crossref.org","openalex.org","api.github.com")):
            return json.loads(raw.decode("utf-8"))
        return raw.decode("utf-8",errors="replace")
    def search(self,query:str,providers:list[str]|None=None)->dict[str,Any]:
        providers=providers or list(self.ENDPOINTS); results=[]; errors={}
        for p in providers:
            if p not in self.ENDPOINTS: errors[p]="Unknown provider"; continue
            try:
                if p=="wikipedia":
                    url=self.ENDPOINTS[p]+"?"+urllib.parse.urlencode({"action":"query","list":"search","srsearch":query,"format":"json"})
                    data=self._get(url)
                    for x in data.get("query",{}).get("search",[])[:5]:
                        results.append({"title":x["title"],"url":"https://en.wikipedia.org/wiki/"+urllib.parse.quote(x["title"].replace(" ","_")),"snippet":re.sub("<[^>]+>","",x.get("snippet","")),"provider":p})
                elif p=="crossref":
                    data=self._get(self.ENDPOINTS[p]+"?"+urllib.parse.urlencode({"query":query,"rows":5}))
                    for x in data.get("message",{}).get("items",[])[:5]:
                        results.append({"title":(x.get("title")or["Untitled"])[0],"url":x.get("URL",""),"snippet":x.get("publisher",""),"provider":p})
                elif p=="openalex":
                    data=self._get(self.ENDPOINTS[p]+"?"+urllib.parse.urlencode({"search":query,"per-page":5}))
                    for x in data.get("results",[])[:5]:
                        results.append({"title":x.get("title")or"Untitled","url":x.get("doi")or x.get("id",""),"snippet":str(x.get("publication_year","")),"provider":p})
                elif p=="github":
                    data=self._get(self.ENDPOINTS[p]+"?"+urllib.parse.urlencode({"q":query,"per_page":5}))
                    for x in data.get("items",[])[:5]:
                        results.append({"title":x["full_name"],"url":x["html_url"],"snippet":x.get("description")or"","provider":p})
                elif p=="arxiv":
                    xml=self._get(self.ENDPOINTS[p]+"?"+urllib.parse.urlencode({"search_query":"all:"+query,"start":0,"max_results":5}))
                    for entry in re.findall(r"<entry>(.*?)</entry>",xml,re.S):
                        t=re.search(r"<title>(.*?)</title>",entry,re.S); u=re.search(r"<id>(.*?)</id>",entry,re.S)
                        if t and u: results.append({"title":" ".join(t.group(1).split()),"url":u.group(1).strip(),"snippet":"arXiv paper","provider":p})
            except Exception as exc: errors[p]=f"{type(exc).__name__}: {exc}"
        if self.memory:
            for item in results:
                if item["url"]: self.memory.record_source(item["url"],item["title"],item["provider"])
        return {"query":query,"results":results,"errors":errors,"offline_or_partial":bool(errors),
                "notice":"Search results are candidate sources, never verified facts."}
