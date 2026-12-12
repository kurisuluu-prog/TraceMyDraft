"""Author-facing dialogue and decision history. Only indexed sidecars belong to a book."""
import argparse
import re

from common import (atomic, cli, digest, encode, ident, need, project, safe, datafile, textfile)

LABELS = {"init":"建书","authorize":"授权","draft":"试写","finalize":"定稿","plan":"设定更新",
          "mode":"切换方式","revoke":"停止","rollback":"撤回","idea":"提出想法","discard":"放弃想法",
          "note":"交接","continuity":"复核承接","select":"重新选稿","discuss":"讨论","feedback":"读后反馈","review":"审稿"}
TALK = {"discuss","feedback","review"}
FIELDS = {"topic","chapter","draft","turns","before","after","reason","reason_from","options",
          "decision","outcome","links","review","preference_hints","change_by"}
OUTCOMES = {"探讨","待定","试写","采纳","转向","搁置","放弃","撤回"}
OPTION_STATES = {"备选","试写","采纳","搁置","放弃"}


def line(value, limit=4000):
    need(isinstance(value,str) and 0<len(value.strip())<=limit,"创作轨迹文本为空或过长。")
    return value


def validate_trace(book,s,r):
    """Validate references before taking an irreversible step, including a paid request."""
    need(type(r.get("private",False)) is bool,"private 必须是布尔值。")
    if "agent" in r:
        line(r["agent"],80)
    kind=r["kind"]
    t=r.get("trace",{})
    need(isinstance(t,dict) and set(t)<=FIELDS,"轨迹只能记录公开交流、选择和作品依据。")
    if r.get("private"):
        need(not t and kind not in TALK,"私下交流不提交内容，操作可用 private 省略原话。")
        return
    if kind in TALK:
        line(t.get("topic"),120)
        need(t.get("turns") or t.get("review"),"讨论须有交流内容或审稿记录。")
    for k in ("topic","before","after","reason","decision"):
        if k in t:
            line(t[k],120 if k=="topic" else 4000)
    if "outcome" in t:
        need(t["outcome"] in OUTCOMES,"未知的讨论状态。")
    if "chapter" in t:
        need(type(t["chapter"]) is int and t["chapter"]>0 and
             t["chapter"]==r.get("chapter",t["chapter"]), "创作轨迹的章号不符。")
    if "draft" in t:
        d=s["drafts"].get(ident(t["draft"]))
        need(d and d["chapter"]==t.get("chapter",r.get("chapter",d["chapter"])),
             "轨迹所指的稿件不存在或章号不符。")
    links=t.get("links",[])
    need(isinstance(links,list) and len(set(links))==len(links) and
         all(k in s["operations"] for k in links),"只能关联已发生的操作。")
    turns=t.get("turns",[])
    need(isinstance(turns,list) and len(turns)<=100,"每次只保存本轮相关的对话。")
    for turn in turns:
        need(isinstance(turn,dict) and set(turn)<={"role","form","text","by"}
             and turn["role"] in {"author","agent","model"}
             and turn["form"] in {"原话","摘要"}, "每条交流须注明身份和原话或摘要。")
        line(turn["text"],8000)
        if "by" in turn:
            line(turn["by"],80)
    has_author=bool(r.get("quote") or any(u["role"]=="author" for u in turns))
    if kind=="feedback":
        need(has_author,"读后反馈须有作者发言。")
    if "reason" in t or "reason_from" in t:
        need("reason" in t and t.get("reason_from") in {"作者说明","Agent 判断","原文观察"},
             "原因须说明来自作者、Agent 判断还是原文观察。")
        need(t["reason_from"]!="作者说明" or has_author,"不能把推断写成作者的解释。")
    if "change_by" in t:
        need(t["change_by"] in {"作者","Agent","共同讨论"} and (t["change_by"]=="Agent" or has_author),
             "说明是谁提出了变化，作者转向需要对应的发言。")
    if t.get("outcome")=="转向":
        need(t.get("before") and t.get("after") and t["before"]!=t["after"],"转向须说明原来和现在的想法。")
    options=t.get("options",[])
    need(isinstance(options,list) and len(options)<=20,"请分轮记录创作备选。")
    for o in options:
        need(isinstance(o,dict) and set(o)<={"name","text","state","why"} and
             o["state"] in OPTION_STATES,"备选须注明处理情况。")
        line(o["name"],100)
        line(o["text"])
        if "why" in o:
            line(o["why"])
    if t.get("outcome")=="采纳" or any(o["state"]=="采纳" for o in options):
        need(has_author,"采纳要有作者明确表态。")
    hints=t.get("preference_hints",[])
    need(isinstance(hints,list) and len(hints)<=12,"暂记的偏好须为短列表。")
    for hint in hints:
        line(hint,400)
    if kind=="review" or "review" in t:
        need(kind=="review" and "draft" in t and "review" in t,"审读须另记一条并指定稿件。")
        from critique import validate_review
        validate_review(book,s["drafts"][t["draft"]],t["review"])


def sidecar(book,op):
    sha=op["trail"]
    need(re.fullmatch("[a-f0-9]{64}",sha),"轨迹摘要无效。")
    return safe(book/"journey"/f"{op['seq']:06}-{ident(op['id'])}-{sha[:16]}.json")


def attach(book,s,r,op):
    """Called inside the project transaction. A crash can only leave an unindexed sidecar."""
    previous=s.get("last_op") or {}
    if r.get("private"):
        op["private"]=True
        for container in (op,s.get("grant"),s.get("finalize_grant"),s["batches"].get(op["id"])):
            if container and container["id"]==op["id"]:
                for k in ("quote","writer_quote","finalize_quote","impact"):
                    if container.get(k):
                        container[k]="（作者选择不记录原话）"
    t=r.get("trace",{})
    row={"schema":1,"id":op["id"],"seq":op["seq"],"kind":op["kind"],"at":op["at"],
         "previous":previous.get("trail"),"from_revision":previous.get("result"),"revision":op["result"],
         "agent":r.get("agent","Agent"),"trace":t}
    if r.get("private"):
        row["private"]=True
    elif "quote" in r:
        row["quote"]=r["quote"]
    if "chapter" in r or "chapter" in t:
        row["chapter"]=r.get("chapter",t.get("chapter"))
    keys=[]
    if op["kind"]=="draft":
        keys.append(op["id"])
        row["batch"]=r["batch"]
    if op["kind"]=="continuity":
        keys.append(r["draft"])
        row["batch"]=r["batch"]
    if op["kind"]=="select":
        row["selected"]=r["draft"]
        keys.extend([r["current"],r["draft"]])
    if op["kind"]=="authorize" and r["action"]=="draft":
        row["range"]=[r["from"],r["through"]]
        if r["from"]==r["through"]:
            row["chapter"]=r["from"]
    if op["kind"]=="authorize" and r["action"]=="finalize":
        keys.extend(r["targets"])
    if op["kind"]=="finalize":
        keys.extend(item["draft"] for item in r["items"])
    if "draft" in t:
        keys.append(t["draft"])
    if op["kind"]=="draft" and s["drafts"][op["id"]].get("guard"):
        keys.append(s["drafts"][op["id"]]["guard"]["source"])
    if keys:
        row["drafts"]=list(dict.fromkeys(keys))
        if len({s["drafts"][k]["chapter"] for k in keys})==1:
            row["chapter"]=s["drafts"][keys[0]]["chapter"]
    if "mode" in r:
        row["mode"]=r["mode"]
    if "changes" in r:
        row["changes"]=sorted(r["changes"])
    raw=encode(row)
    op["trail"]=digest(raw)
    path=sidecar(book,op)
    if path.exists():
        need(path.read_bytes()==raw,"同名轨迹内容不同，保留原件。")
    else:
        atomic(path,raw)


def load_event(book,s,op,prev):
    if "trail" not in op:
        return legacy_row(s,op,prev)
    path=sidecar(book,op)
    need(path.is_file() and digest(path.read_bytes())==op["trail"],"轨迹记录缺失或已改变。")
    row=datafile(path)
    need(row["schema"]==1 and row["previous"]==prev.get("trail") and
         row["from_revision"]==prev.get("result") and row["revision"]==op["result"] and
         all(row[k]==op[k] for k in ("id","seq","kind","at")), "轨迹时间线与版本历史不符。")
    need(all(k in s["drafts"] for k in row.get("drafts",[])),"轨迹所指的稿件缺失。")
    return row


def legacy_row(s,op,prev):
    row={k:op[k] for k in ("id","seq","kind","at","quote") if k in op}
    row.update(revision=op["result"],from_revision=prev.get("result"),trace={},
               legacy=True,omitted=op.get("omitted",False))
    if op["id"] in s["drafts"]:
        d=s["drafts"][op["id"]]
        row.update(chapter=d["chapter"],drafts=[d["id"]],batch=d["batch"])
    if op["id"] in s["batches"]:
        g=s["batches"][op["id"]]
        row["range"]=[g["from"],g["through"]]
        if g["from"]==g["through"]:
            row["chapter"]=g["from"]
    if op.get("targets"):
        row["drafts"]=op["targets"]
    if op["kind"]=="finalize" and op.get("approval"):
        approval=s["operations"].get(op["approval"],{})
        if approval.get("targets"):
            row["drafts"]=approval["targets"]
    if row.get("drafts") and len({s["drafts"][k]["chapter"] for k in row["drafts"]})==1:
        row["chapter"]=s["drafts"][row["drafts"][0]]["chapter"]
    return row


def validate_chain(book,s,full):
    prev={}
    for op in s["operations"].values():
        need(not prev.get("trail") or op.get("trail"),"连续创作轨迹中有缺口。")
        if "trail" in op and (full or op["seq"]==s["seq"]):
            load_event(book,s,op,prev)
        prev=op


def timeline(book,s,chapter=None,topic=None,draft=None,related=None,focus=None):
    result=[]
    ideas={r["id"]:r for r in s["ideas"]}
    prev={}
    for op in s["operations"].values():
        row=load_event(book,s,op,prev)
        ref=op["id"] if op["kind"]=="idea" else op.get("adopt") or op.get("idea")
        if ref and ref in ideas:
            row["idea_ref"]={"id":ref,"status":ideas[ref]["status"]}
            if focus=="unused" and op["kind"]=="idea":
                row["idea_ref"]["text"]=textfile(book/"ideas"/(ident(ref)+".md")).strip()
        prev=op
        row["label"]=LABELS.get(row["kind"],row["kind"])
        result.append(row)
    if related:
        need(related in s["operations"],"未找到关联的操作。")
        connected={related}
        while True:
            size=len(connected)
            for row in result:
                ids={row["id"],*row["trace"].get("links",[]),*row.get("drafts",[])}
                if row.get("batch"):
                    ids.add(row["batch"])
                if row.get("idea_ref"):
                    ids.add(row["idea_ref"]["id"])
                if connected & ids:
                    connected.update(ids)
            if len(connected)==size:
                break
        result=[r for r in result if r["id"] in connected]
    if chapter:
        result=[r for r in result if r.get("chapter")==chapter or
                ("range" in r and r["range"][0]<=chapter<=r["range"][1]) or
                any(s["drafts"][k]["chapter"]==chapter for k in r.get("drafts",[]))]
    if draft:
        result=[r for r in result if draft in r.get("drafts",[])]
    if topic:
        result=[r for r in result if topic.casefold() in r["trace"].get("topic","").casefold()]
    if focus=="changes":
        result=[r for r in result if r["trace"].get("outcome") in {"转向","撤回"}
                or r["kind"] in {"rollback","select"}]
    if focus=="unused":
        result=[r for r in result if r["kind"] in {"idea","discard"} or
                any(o["state"] in {"备选","搁置","放弃"} for o in r["trace"].get("options",[]))]
    return result


def main():
    from check_state import read,validate
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--chapter",type=int)
    p.add_argument("--topic")
    p.add_argument("--focus",choices=["changes","unused"],help="只看转向或曾经的备选想法")
    p.add_argument("--draft")
    p.add_argument("--related",help="按讨论关联、批次和稿件追溯上下文")
    a=p.parse_args()
    book=project(a.project)
    s=read(book)
    validate(book,s)
    return timeline(book,s,a.chapter,a.topic,a.draft,a.related,a.focus)


if __name__=="__main__":
    cli(main)
