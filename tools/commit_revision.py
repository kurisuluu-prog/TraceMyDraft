"""Single project writer. Accept a JSON request from a file or standard input."""
import argparse
from contextlib import nullcontext
import json
import re
from providers import protect, validate_writer, confirm_provider

from common import (atomic, canonical, cli, datafile, digest, encode, ident, need,
                    now, project, safe, textfile)
from count_words import count, measure
from check_state import (MODES, draft_file, find_draft, progress, read, status, validate)
from lock import writer, inspect
from journey import TALK, attach, validate_trace
from dialogue import ensure_source, patch_dialogue, verify_edit
from snapshot import (add_chapter, create, edition, snapshot, update, verify_snapshot)


def initial(book, req, source):
    for folder in ("ideas","drafts","reports"):
        safe(book/folder).mkdir(exist_ok=True)
    s = dict(schema=1, project_id=book.name, source=source or {"kind":"new"},
             seq=0, mode="director", versions={}, operations={}, batches={},
             grant=None, finalize_grant=None, scoped_prefs=[], active={}, draft=None,
             drafts={}, ideas=[], pending=[], style_sample=None, lock=None,
             next="听作者的想法，先给一段可修改的试读。")
    snapshot(book,s,req["id"],lambda path:create(path,req["story"]))
    return s


def nonempty(text):
    need(isinstance(text,str) and text.strip(), "缺少必要的原话或文本。")
    return text.strip()


def cancel(s, reason):
    if s["grant"]:
        g = s["grant"]
        g["status"] = reason
        s["batches"][g["id"]] = g
        if g.get("restore_mode"):
            s["mode"] = g["restore_mode"]
        s["grant"] = None


def affect(s, start):
    for n in list(s["active"]):
        if int(n) >= start:
            del s["active"][n]
    s["draft"] = None
    s["finalize_grant"] = None


def authorize(book, s, r):
    quote = nonempty(r["quote"])
    key = r["id"]
    need("writer_quote" not in r or "writer" in r, "缺少指定的代写模型。")
    if r["action"]=="finalize":
        need(not (s["grant"] or {}).get("review_next"),"应先核对云端原稿并记录承接信息。")
        need("writer" not in r,"云端代写不能授权定稿。")
        need("guard" not in r,"对白范围应在试写时设置。")
        ids=r["targets"]
        need(isinstance(ids,list) and ids and len(ids)==len(set(ids)),"应列出要采用的不同草稿编号。")
        need(all(k in s["active"].values() for k in ids),"不可定稿过期或未展示的稿件。")
        s["finalize_grant"]=dict(id=key,action="finalize",quote=quote,issued_at=now(),
                                 revision=s["revision"],targets={k:s["drafts"][k]["sha256"] for k in ids})
        s["next"]="核查作者批准的特定版本，再定稿。"
        return
    need(r["action"]=="draft","只接受 draft 或 finalize。")
    start, end = r["from"],r["through"]
    need(type(start) is int and type(end) is int and 1<=start<=end, "授权范围错误。")
    if start > s["last_final"]+1:
        need(str(start-1) in s["active"],"缺少承接草稿，不能跳过前章。")
        need(r.get("continue_from")==s["active"][str(start-1)],"新批次须明确核对并引用上批承接草稿。")
    if r.get("after_check"):
        need(r["after_check"] is True and nonempty(r["finalize_quote"]), "批量定稿需要单独授权。")
    cancel(s, "replaced")
    g = {"id":key, "action":"draft", "from":start, "through":end, "quote":quote, "issued_at":now(),
         "status":"active", "written":{}, "continue_from":r.get("continue_from"),
         "after_check":r.get("after_check",False), "finalize_quote":r.get("finalize_quote","")}
    if "guard" in r:
        need(start==end,"局部对白修订一次只针对一章。")
        ensure_source(book,s,r["guard"],start)
        g["guard"]=r["guard"]
    if "writer" in r:
        g["writer"]=validate_writer(r["writer"])
        confirm_provider(g["writer"],r.get("writer_quote",quote))
        if "writer_quote" in r:
            g["writer_quote"]=nonempty(r["writer_quote"])
        need(not g["after_check"], "云端只允许交付草稿，须看到结果后另行定稿。")
    if "mode" in r:
        need(r["mode"] in MODES, "未知模式。")
        g["restore_mode"]=s["mode"]
        s["mode"]=r["mode"]
    for pref in r.get("preferences",[]):
        n=pref["chapter"]
        need(type(n) is int and start<=n<=end, "本章偏好超出授权。")
        scoped={"scope":f"chapter:{n}","text":nonempty(pref["text"]),"batch":key,"expires_at_final":n}
        if "key" in pref:
            scoped["key"]=ident(pref["key"])
            need(not any(p["scope"]==scoped["scope"] and p["batch"]==key and
                         p.get("key")==scoped["key"] for p in s["scoped_prefs"]),"同章同批的偏好发生冲突。")
        s["scoped_prefs"].append(scoped)
    s["grant"]=g
    s["batches"][key]=g
    s["finalize_grant"]=None
    s["next"]=f"试写第 {start} 章，止于第 {end} 章。"


def save_once(dest, text):
    path=safe(dest)
    if path.exists():
        need(digest(path.read_bytes())==digest(text.encode()), "同名内容已存在且不同，保留原件。")
    else:
        atomic(path,text)


def previous(s,g,n):
    need(not g.get("review_next"),"先核对上章实际返回的正文并记录承接信息。")
    prior=s["active"].get(str(n-1)) if n>s["last_final"]+1 else None
    if n>s["last_final"]+1:
        need(prior and (s["drafts"][prior]["batch"]==g["id"] or g["continue_from"]==prior),
             "前章不属于本批，也未明确承接它。")
        need(not s["drafts"][prior]["sample"], "试读片段不能当作完整前章。")
    return prior


def confirm_continuity(s,r):
    g=s["grant"]
    need(g and g.get("writer") and g.get("review_next") and g["review_next"]==r["draft"] and g["id"]==r["batch"],
         "没有待核对的同批云端草稿。")
    d=find_draft(s,r["draft"])
    need(d["sha256"]==r["sha256"] and s["active"].get(str(d["chapter"]))==d["id"],
         "请先核对本批实际收到的草稿。")
    d["continuity"]=nonempty(r["continuity"])
    s["draft"]=d
    del g["review_next"]
    s["batches"][g["id"]]=g
    s["next"]=f"承接本批已复核的草稿，继续第 {d['chapter']+1} 章。"


def draft(book,s,r,generated=None):
    g=s["grant"]
    need(g and r["batch"]==g["id"],"没有匹配的试写授权或批次已结束。")
    if g.get("writer"):
        need(generated and generated["writer"] == g["writer"] and
             generated["output_sha256"] == digest(r["text"].encode()),
             "指定云端代写的批次不接收本地替写，请使用 cloud_writer.py。")
    else:
        need(not generated, "本批未授权云端代写。")
    n=r["chapter"]
    need(type(n) is int and n==g["from"]+len(g["written"]) and n<=g["through"],"章号不在下一个授权位置。")
    key=r["id"]
    guard=r.get("guard",g.get("guard"))
    need("guard" not in g or guard==g["guard"],"不可改变作者授权的对白范围。")
    need("guard" not in r or guard, "对白范围无效。")
    need("edits" not in r or guard, "替换台词需要给出对白范围。")
    if guard:
        before=ensure_source(book,s,guard,n)
        need(r.get("sample",False)==s["drafts"][guard["source"]]["sample"],"局部修订须保持原稿的完整或试读属性。")
    if "edits" in r:
        need("text" not in r and not generated,"只提供 edits 或整份正式改稿中的一个。")
        raw=patch_dialogue(before,guard,r["edits"])
    else:
        raw=r["text"]
    text=nonempty(raw).replace("\r\n","\n").replace("\r","\n")+"\n"
    need(count(text)>0, "正文不能为空。")
    need(not re.search(r"(?m)^\s*(?:#{1,6}\s|第[零〇一二三四五六七八九十百千万两\d]+章(?:\s|$|[：:])|(?:本章完|待续|以下为修订|作者说明)|[=-]{3,}\s*$)",text),
         "正文含标题、说明或章节标记，请移除。")
    prior=previous(s,g,n)
    info = dict(id=key,batch=g["id"],chapter=n,title=nonempty(r["title"]),
                path=f"drafts/{n:04}-{key}.md",base=s["revision"],valid_on=s["revision"],
                words=count(text),sha256=digest(text.encode()),sample=r.get("sample",False),
                previous=prior,continuity=r.get("continuity",""),at=now())
    need(type(info["sample"]) is bool and isinstance(info["continuity"],str), "草稿字段类型错误。")
    if n<g["through"]:
        need(not info["sample"] and (generated or info["continuity"].strip()),
             "连写须提供完整草稿和临时情节记录 continuity。")
        if generated:
            g["review_next"]=key
    info["origin"]=generated or {"type":"agent","name":r.get("agent","Agent")}
    if "label" in r:
        info["label"]=nonempty(r["label"])
        need(len(info["label"])<=60, "稿件简称至多 60 个字。")
    if guard:
        info["guard"]=guard
        info["changed_quotes"]=verify_edit(before,text,guard)
    save_once(draft_file(book,info),text)
    affect(s,n)
    s["drafts"][key]=info
    s["active"][str(n)]=key
    s["draft"]=info
    g["written"][str(n)]=key
    s["batches"][g["id"]]=g
    s["pending"]=[p for p in s["pending"] if not re.fullmatch(r"第 [0-9]+ 章尚未定稿",p)]
    s["pending"].extend(f"第 {i} 章尚未定稿" for i in s["active"])
    if n==g["through"]:
        cancel(s,"complete")
        s["next"]="试写范围已完成，等作者反馈。"
    elif generated:
        s["next"]=f"核对第 {n} 章云端原稿，记录临时情节后再继续第 {n+1} 章。"
    else:
        s["next"]=f"承接本批草稿，继续第 {n+1} 章。"
    if g["after_check"]:
        targets={k:s["drafts"][k]["sha256"] for k in g["written"].values()
                 if k in s["active"].values()}
        s["finalize_grant"]=dict(id=g["id"],action="finalize",quote=g["finalize_quote"],
                                 issued_at=g["issued_at"],revision=s["revision"],targets=targets)


def finalize(book,s,r):
    a=s["finalize_grant"]
    need(a and r["approval"]==a["id"],"没有当前稿件的定稿授权。")
    items=r["items"]
    need(isinstance(items,list) and items and len(items)==len(a["targets"])
         and {i["draft"] for i in items}==set(a["targets"]), "定稿清单必须与批准的草稿一致。")
    order=[s["drafts"][i["draft"]]["chapter"] for i in items]
    need(order==sorted(order),"按章序定稿。")
    old_last=s["last_final"]
    if order[0]<=old_last:
        need(isinstance(r.get("impact"),str) and r["impact"].strip() and r.get("rechecked_through")==old_last,
             "修订已定稿章节须提供影响分析并复核至原末章。")
    def edit(path):
        story=datafile(path/"story.json")
        for item in items:
            d=s["drafts"][item["draft"]]
            need(not d["sample"],"试读片段不能直接定稿，请先完成整章。")
            txt=textfile(draft_file(book,d))
            need(digest(txt.encode())==a["targets"][d["id"]],"稿件内容已变，须重新确认。")
            measure(txt,story["target_words_per_chapter"],story["tolerance_percent"],False)
            need(item.get("passed") is True, "核查未通过。")
            add_chapter(path,d,txt,item["summary"],nonempty(item["review"]))
        changes=r.get("changes",{})
        need("story" not in changes, "设定修改与定稿分开处理。")
        need("preferences" not in changes.get("craft",{}),"新偏好需要作者确认后另用 plan 提交。")
        update(path, changes, revising=order[0]<=old_last,operation=r["id"])
    snapshot(book,s,r["id"],edit)
    for n in order:
        s["active"].pop(str(n))
    for key in s["active"].values():
        s["drafts"][key]["valid_on"]=s["revision"]
    s["draft"]=s["drafts"][list(s["active"].values())[-1]] if s["active"] else None
    s["scoped_prefs"]=[p for p in s["scoped_prefs"] if p["expires_at_final"] not in order]
    s["finalize_grant"]=None
    s["pending"]=[p for p in s["pending"] if not re.fullmatch(r"第 [0-9]+ 章尚未定稿",p)]
    s["pending"].extend(f"第 {i} 章尚未定稿" for i in s["active"])
    remaining=progress(s)["remaining"]
    s["next"]=f"继续第 {remaining[0]} 章。" if remaining else "定稿已保存，按作者意见继续。"


def change(book,s,r,generated=None):
    kind=r["kind"]
    need("writer" not in r or kind=="authorize", "须单独授权云端代写。")
    if kind in TALK:
        need(set(r)<={"id","kind","expected","trace","agent","quote","next","pending"},
             "讨论、审稿和读后反馈不直接改变设定、授权或书稿。")
    elif kind=="authorize":
        authorize(book,s,r)
    elif kind=="draft":
        draft(book,s,r,generated)
    elif kind=="continuity":
        confirm_continuity(s,r)
    elif kind=="finalize":
        finalize(book,s,r)
    elif kind=="select":
        nonempty(r["quote"])
        selected=find_draft(s,ident(r["draft"]))
        n=selected["chapter"]
        old=s["active"].get(str(n))
        need(old and old!=selected["id"] and r["current"]==old,"重新选稿须指出当前的另一份活动稿。")
        need(selected["valid_on"]==s["revision"],"这份旧稿没有核对当前设定，须另行复核试写。")
        if n>s["last_final"]+1:
            need(selected.get("previous")==s["active"].get(str(n-1)),"承接的上一章已经变化。")
        downstream={k:v for k,v in s["active"].items() if int(k)>n}
        need(r.get("affected",{})==downstream,"请先确认受影响的后续草稿。")
        cancel(s,"revoked")
        affect(s,n)
        s["active"][str(n)]=selected["id"]
        s["draft"]=selected
        s["pending"]=[p for p in s["pending"] if not re.fullmatch(r"第 [0-9]+ 章尚未定稿",p)]
        s["pending"].extend(f"第 {i} 章尚未定稿" for i in s["active"])
        s["next"]="已切换当前稿，保留不同版本，等作者确认。"
    elif kind=="revoke":
        nonempty(r["quote"])
        cancel(s,"revoked")
        s["finalize_grant"]=None
        s["next"]="按作者要求暂停，保留已有内容。"
    elif kind=="mode":
        nonempty(r["quote"])
        need(r["mode"] in MODES,"未知模式。")
        s["mode"]=r["mode"]
        if s["grant"]:
            s["grant"].pop("restore_mode",None)
            s["batches"][s["grant"]["id"]]=s["grant"]
    elif kind=="idea":
        txt=nonempty(r["text"])+"\n"
        save_once(book/"ideas"/(r["id"]+".md"),txt)
        s["ideas"].append(dict(id=r["id"],sha256=digest(txt.encode()),status="candidate"))
    elif kind=="discard":
        nonempty(r["quote"])
        row=next((i for i in s["ideas"] if i["id"]==r["idea"]),None)
        need(row and row["status"]=="candidate","候选不存在。")
        row["status"]="discarded"
    elif kind=="plan":
        nonempty(r["quote"])
        need(r["changes"],"缺少已确认的变更。")
        if r.get("adopt"):
            row=next((i for i in s["ideas"] if i["id"]==r["adopt"]),None)
            need(row and row["status"]=="candidate","只能采纳当前候选。")
            row["status"]="adopted"
        if s["active"]:
            need(r.get("reviewed")==s["active"],"先复核设定对在写草稿的影响，再传入 reviewed 对照表。")
        snapshot(book,s,r["id"],lambda path:update(path,r["changes"],operation=r["id"]))
        if r.get("adopt"):
            row["adopted_in"]=s["revision"]
        for key in s["active"].values():
            s["drafts"][key]["valid_on"]=s["revision"]
        if s["draft"]:
            s["draft"]=find_draft(s,s["draft"]["id"])
        s["finalize_grant"]=None
    elif kind=="rollback":
        nonempty(r["quote"])
        rev=r["revision"]
        need(rev in s["versions"] and rev!=s["revision"],"只能恢复一个不同的、已登记的版本。")
        path=edition(book,rev)
        chapters=verify_snapshot(path,s["versions"][rev])
        ancestry=set()
        parent=rev
        while parent:
            need(parent in s["versions"] and parent not in ancestry,"历史版本关系无效。")
            ancestry.add(parent)
            parent=datafile(edition(book,parent)/"manifest.json")["parent"]
        for idea in s["ideas"]:
            if idea.get("adopted_in") and idea["status"]!="discarded":
                idea["status"]="adopted" if idea["adopted_in"] in ancestry else "candidate"
        cancel(s,"revoked")
        affect(s,1)
        s.update(revision=rev,last_final=len(chapters),title=datafile(path/"story.json")["title"],
                 scoped_prefs=[],pending=["后续草稿保留为历史，复用前须核对正文。"],
                 next="已撤回，等作者指定下一步。")
    elif kind=="note":
        need("next" in r or "pending" in r, "请提供待办或下一步。")
    else:
        raise ValueError("未知操作类型。")
    for key in ("next","pending"):
        if key in r:
            s[key]=r[key]


def submit(book, req, *, source=None, hook=None, held=None, generated=None):
    protect(json.dumps(req,ensure_ascii=False))
    key=ident(req["id"])
    kind=req["kind"]
    signature=canonical(req)
    if kind=="init":
        book.mkdir(parents=True,exist_ok=True)
    need(book.is_dir(),"项目尚未建立。")
    if held:
        need(held==inspect(book), "写入锁已变化。")
    with (nullcontext() if held else writer(book,key)):
        if safe(book/"project.json").is_file():
            s=read(book)
            validate(book,s)
            old=s["operations"].get(key)
            if old:
                need(old["digest"]==signature,"操作编号已使用且输入不同，先查看历史。")
                atomic(book/"STATUS.md",status(s))
                return {"replayed":True,"operation":old,"current":progress(s)}
            need(key.casefold() not in {k.casefold() for k in s["operations"]},"编号仅大小写不同，请更换唯一编号。")
            need(kind!="init","已有作品，禁止覆盖。")
            need(req.get("expected")==s["seq"],"基准已变化，请重新读取进度再操作。")
            validate_trace(book,s,req)
            change(book,s,req,generated)
        else:
            need(kind=="init" and req.get("expected",0)==0,"缺少初始版本。")
            validate_trace(book,{"operations":{},"drafts":{}},req)
            s=initial(book,req,source)
        s["seq"]+=1
        op=dict(id=key,kind=kind,seq=s["seq"],digest=signature,result=s["revision"],at=now())
        for field in ("quote","impact","approval","action","adopt","idea","targets"):
            if field in req:
                op[field]=req[field]
        attach(book,s,req,op)
        s["operations"][key]=op
        s["last_op"]=op
        validate(book,s)
        if hook:
            hook("before")
        atomic(book/"project.json",encode(s))
        if hook:
            hook("after")
        atomic(book/"STATUS.md",status(s))
        return {"replayed":False,"operation":op,"current":progress(s)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("request",help="JSON 路径或 -")
    a=parser.parse_args()
    return submit(project(a.project),datafile(a.request))


if __name__=="__main__":
    cli(main)
