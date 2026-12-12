"""Write one self-contained HTML snapshot. Public mode includes only the current finalized chapters."""
import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json

from common import ROOT, cli, datafile, need, project, safe, textfile
from check_state import check, read
from critique import scan
from dialogue import original
from journey import timeline
from para_index import blocks
from providers import protect
from snapshot import edition

ASSETS=ROOT/"reader"


def model(book,*,studio=False,with_trail=False,focus=None,captions=None):
    need(not with_trail or studio,"创作轨迹仅可出现在作者私用页。")
    need(studio or not (focus or captions),"读者页只能展示当前定稿。")
    current=check(book,full=True)
    need(not current["locked"],"正在写入，请稍后生成阅读页。")
    s=read(book)
    need(s["seq"]==current["seq"],"生成期间进度已变。")
    path=edition(book,s["revision"])
    chapters={}
    final={}
    for row in datafile(path/"chapters.json"):
        n=row["chapter"]
        final[n]=row["draft_id"]
        txt=textfile(path/f"chapters/{n:04}.md")
        key=row["draft_id"] if studio else f"chapter{n}"
        versions=[] if studio else [{"id":key,"title":row["title"],"tag":"定稿","words":row["words"],
                                      "text":[b["text"] for b in blocks(txt)]}]
        chapters[n]={"n":n,"title":row["title"],"pick":key,"versions":versions}
    need(chapters or studio,"暂无可公开的定稿。可以用 --studio 生成私用页。")
    out={"title":s["title"],"studio":studio,"withTrail":with_trail}
    if studio:
        captions=captions or {}
        notes={}
        if with_trail:
            events=timeline(book,s)
            for e in events:
                for note in e["trace"].get("review",[]):
                    notes.setdefault(e["trace"]["draft"],[]).append({**note,"by":e["agent"],"event":e["id"]})
                for k in ("previous","schema"):
                    e.pop(k,None)
            out["events"]=events
        for k,d in s["drafts"].items():
            n=d["chapter"]
            chapter=chapters.setdefault(n,{"n":n,"title":d["title"],"pick":k,"versions":[]})
            is_active=s["active"].get(str(n))==k
            is_final=final.get(n)==k
            if is_active or (n not in final and str(n) not in s["active"]):
                chapter.update(pick=k,title=d["title"])
            tag="定稿" if is_final else ("试读" if d["sample"] else "草稿") if is_active else "历史稿"
            origin=d.get("origin",{})
            cloud=origin.get("type")=="cloud"
            spec=origin.get("writer",{})
            name=spec.get("model") if cloud else origin.get("name")
            label=captions.get(k) or d.get("label") or name or ("初稿" if not chapter["versions"] else "修订稿")
            txt=original(book,d)
            v={"id":k,"title":d["title"],"tag":tag,"label":label,"by":name,
               "words":d["words"],"at":d["at"],"base":d["base"],"sample":d["sample"],
               "text":[b["text"] for b in blocks(txt)],"cues":scan(txt)["cues"],"notes":notes.get(k,[])}
            if cloud:
                v["cloud"]={"provider":spec["provider"],"requested":spec["model"],
                            "model":origin["reported_model"],"usage":origin["usage"]}
            if d.get("guard"):
                v["source"]=d["guard"]["source"]
                v["changes"]=d["changed_quotes"]
            chapter["versions"].append(v)
        need(not focus or focus in s["drafts"],"指定的初始稿件不存在。")
        out.update(initial=focus or (s["draft"] or {}).get("id"),rev=s["revision"],seq=s["seq"])
    out["chapters"]=[chapters[n] for n in sorted(chapters)]
    need(all(c["pick"] in {v["id"] for v in c["versions"]} for c in out["chapters"]),"阅读页缺少对应稿件。")
    need(read(book)["seq"]==s["seq"],"书稿有变化，请重新生成。")
    return out


def render(data):
    template=textfile(ASSETS/"page.tpl")
    script=textfile(ASSETS/"app.js")
    style=textfile(ASSETS/"style.css")
    token=b64encode(sha256(script.encode()).digest()).decode("ascii")
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    protect(payload)
    payload=payload.replace("&",r"\u0026").replace("<",r"\u003c").replace(">",r"\u003e")
    title=escape(data["title"])
    import re
    mapping={"SCRIPT":script,"STYLE":style,"HASH":token,"DATA":payload,"TITLE":title}
    return re.sub(r"@@([A-Z]+)@@",lambda m:mapping[m[1]],template)


def export(book,dest,**options):
    target=safe(dest)
    need(target.suffix.casefold()==".html" and not target.exists(),"请使用未占用的 .html 文件名。")
    data=model(book,**options)
    raw=render(data).encode()
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("xb") as f:
        f.write(raw)
    return {"path":str(target),"studio":data["studio"],"with_trail":data["withTrail"],
            "chapters":len(data["chapters"]),"bytes":len(raw)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("output")
    p.add_argument("--studio",action="store_true",help="私用，包含历史稿和未定稿")
    p.add_argument("--with-trail",action="store_true",help="私用，包含交流和审稿原文")
    p.add_argument("--focus",help="打开时显示的草稿编号")
    a=p.parse_args()
    return export(project(a.project),a.output,studio=a.studio,with_trail=a.with_trail,focus=a.focus)


if __name__=="__main__":
    cli(main)
