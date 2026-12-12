"""Read-only checks by default. Rebuild only the derived STATUS.md on explicit request."""
import argparse
from common import ROOT, atomic, cli, datafile, digest, ident, need, project, safe, textfile
import re
from lock import writer
from providers import validate_writer
from journey import validate_chain
from dialogue import original, verify_edit
from snapshot import edition, verify_snapshot

MODES = {"director":"导演", "writer":"编剧", "reader":"读者"}


def read(book):
    return datafile(book/"project.json")


def find_draft(state, key):
    need(key in state["drafts"], f"没有草稿 {key}。")
    return state["drafts"][key]


def draft_file(book, draft):
    ident(draft["id"])
    name = f"drafts/{draft['chapter']:04}-{draft['id']}.md"
    need(draft["path"] == name, "草稿路径与编号不符。")
    return safe(book/name)


def progress(state):
    grant = state["grant"]
    remaining = [] if not grant else [n for n in range(grant["from"], grant["through"]+1)
                                       if str(n) not in grant["written"]]
    return {"writer":grant.get("writer") if grant else None,
            "review_next":grant.get("review_next") if grant else None,
            "project":state["project_id"], "title":state["title"], "seq":state["seq"],
            "mode":state["mode"], "revision":state["revision"], "last_final":state["last_final"],
            "active":state["active"], "remaining":remaining, "pending":state["pending"], "next":state["next"]}


def status(state):
    v = progress(state)
    lines = [f"# {v['title']}　交接摘要", "", "仅供 Agent 接手，当前进度以 project.json 为准。", "",
             f"- 进度序号 {v['seq']}，正式版本 {v['revision']}，已定稿 {v['last_final']} 章。",
             f"- 模式：{MODES[v['mode']]}。剩余试写章号：{v['remaining'] or '无'}。",
             f"- 下一步：{v['next']}", "", "## 尚待处理", ""]
    lines += ["- "+x for x in v["pending"]] or ["无"]
    lines.extend(["", "## 可用草稿", ""])
    for n, key in sorted(v["active"].items(), key=lambda kv:int(kv[0])):
        d = find_draft(state,key)
        lines.append(f"- 第 {n} 章《{d['title']}》 {d['path']}（{d['words']} 字，批次 {d['batch']}）")
    if not v["active"]:
        lines.append("无。")
    lines.extend(["", "先核对授权和视角。未经作者确认不可定稿，候选想法不可带入正文。",""])
    return "\n".join(lines)


def validate_origin(book, d, batch, *, verify_text):
    origin=d.get("origin",{})
    spec=batch.get("writer")
    if not spec:
        need(not origin or (origin.get("type")=="agent" and isinstance(origin.get("name"),str)
             and origin["name"].strip()),"本地草稿来源不符。")
        return
    need(origin.get("type")=="cloud" and origin.get("writer")==spec
         and all(re.fullmatch("[a-f0-9]{64}",origin.get(k,"")) for k in
                 ("request_sha256","seal","output_sha256")), "云端执笔来源与授权不一致。")
    usage=origin["usage"]
    need(isinstance(usage,dict) and set(usage)<={"prompt_tokens","completion_tokens","total_tokens"}
         and all(type(v) is int and v>=0 for v in usage.values()), "代写用量信息无效。")
    if verify_text:
        raw=textfile(draft_file(book,d)).strip()
        need(digest(raw.encode())==origin["output_sha256"], "云端原文与已保存正文不符。")


def validate(book, state, *, full=False):
    s = state
    need(s["schema"]==1 and ident(s["project_id"]) == book.name and s["mode"] in MODES, "项目编号、格式或模式错误。")
    rev = s["revision"]
    need(rev in s["versions"], "进度未指向已登记的版本。")
    path = edition(book,rev)
    chapters = verify_snapshot(path,s["versions"][rev])
    need(s["last_final"] == len(chapters) and s["title"] == datafile(path/"story.json")["title"],
         "标题或正式章数与生效版本冲突。")
    if full:
        for r, h in s["versions"].items():
            verify_snapshot(edition(book,r),h)
    need(s["seq"] == len(s["operations"]) > 0 and s["last_op"] == list(s["operations"].values())[-1],
         "进度序号与操作记录不符。")
    need(s["last_op"]["result"] == rev, "最近操作版本与进度指针冲突。")
    for i,(key,row) in enumerate(s["operations"].items(),1):
        need(key == row["id"] and row["seq"]==i and row["result"] in s["versions"], "操作历史不完整。")
    validate_chain(book,s,full)
    need(isinstance(s["pending"],list) and all(isinstance(x,str) for x in s["pending"])
         and isinstance(s["next"],str), "待办和下一步格式错误。")
    for key, d in s["drafts"].items():
        need(d["id"] == key and d["base"] in s["versions"] and d["batch"] in s["batches"], "草稿来源不明。")
        verify_text = full or key in s["active"].values()
        validate_origin(book,d,s["batches"][d["batch"]],verify_text=verify_text)
        guard=s["batches"][d["batch"]].get("guard")
        need(not guard or guard==d.get("guard"),"保存的对白修订范围与原授权不符。")
        if verify_text and d.get("guard"):
            guard=d["guard"]
            source=find_draft(s,guard["source"])
            need(source["chapter"]==d["chapter"] and source["sample"]==d["sample"] and
                 verify_edit(original(book,source),original(book,d),guard)==d["changed_quotes"],
                 "对白修订记录与原稿不符。")
        if verify_text:
            file = draft_file(book,d)
            need(file.is_file() and digest(file.read_bytes()) == d["sha256"], f"草稿 {key} 丢失或已被改动。")
    for n,key in s["active"].items():
        d = find_draft(s,key)
        need(str(d["chapter"]) == n and d["valid_on"] == rev, f"草稿 {key} 需要复核当前版本。")
        if int(n)>s["last_final"]+1:
            need(d.get("previous") == s["active"].get(str(int(n)-1)) and d.get("previous"),
                 "后章与上一章草稿引用不符。")
    need(bool(s["active"]) == (s["draft"] is not None), "活动草稿与当前指针数量冲突。")
    if s["draft"] is not None:
        need(s["draft"]["id"] in s["active"].values() and s["draft"]==find_draft(s,s["draft"]["id"]),
             "当前稿件指针不一致。")
    g = s["grant"]
    if g:
        need(g["action"]=="draft" and g == s["batches"][g["id"]] and g["status"]=="active"
             and 1 <= g["from"] <= g["through"], "试写授权错误。")
        if g.get("review_next"):
            last=g["from"]+len(g["written"])-1
            need(g.get("writer") and last<g["through"] and g["written"].get(str(last))==g["review_next"]
                 and s["active"].get(str(last))==g["review_next"],"待复核草稿与批次不符。")
        for n,key in g["written"].items():
            need(g["from"]<=int(n)<=g["through"] and find_draft(s,key)["batch"]==g["id"],
                 "连写进度超出授权。")
    approval = s["finalize_grant"]
    if approval:
        need(approval["action"]=="finalize" and approval["revision"] == rev, "定稿许可已失效。")
        for key,h in approval["targets"].items():
            need(key in s["active"].values() and find_draft(s,key)["sha256"]==h, "定稿对象有变。")
    for batch_id, batch in s["batches"].items():
        need(batch_id==batch["id"] and s["operations"][batch_id]["kind"]=="authorize"
             and batch["status"] in {"active","complete","replaced","revoked"}, "批次历史不完整。")
        if "writer" in batch:
            validate_writer(batch["writer"])
            need(not batch["after_check"], "云端批次不能同时自动定稿。")
        nums=sorted(int(n) for n in batch["written"])
        need(nums==list(range(batch["from"],batch["from"]+len(nums)))
             and (not nums or nums[-1]<=batch["through"]), "批次章号有缺口。")
        if batch["status"]=="complete":
            need(nums and nums[-1]==batch["through"], "已完成批次缺章。")
        for n,key in batch["written"].items():
            d=find_draft(s,key)
            need(d["batch"]==batch_id and d["chapter"]==int(n),"批次指向了不符的草稿。")
    for item in s["ideas"]:
        file = safe(book/"ideas"/(ident(item["id"])+".md"))
        need(file.is_file() and digest(file.read_bytes()) == item["sha256"], "候选记录异常。")
    return progress(s)


def check(book, repair=False, full=False):
    s = read(book)
    output = validate(book,s,full=full)
    summary = safe(book/"STATUS.md")
    if repair:
        atomic(summary, status(s))
    need(summary.is_file() and textfile(summary) == status(s), "仅交接摘要过期，核对锁后使用 --repair-status。")
    output["locked"] = safe(book/".write.lock").exists() and not repair
    need(read(book)["seq"] == s["seq"], "检查中进度变化，请重新检查。")
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",nargs="?",help="作品编号；仅一部作品时自动选择。")
    p.add_argument("--repair-status",action="store_true")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    if not a.project:
        entries=sorted(safe(ROOT/"projects").glob("*/project.json"))
        if not entries:
            need(not a.repair_status and not a.full, "没有可修复或检查的作品。")
            return {"projects":[], "next":"新工作区。请从作者想写的第一个画面开始，在同意保存后用 init 建书。"}
        if len(entries)>1:
            need(not a.repair_status and not a.full,"有多部作品，请指定项目编号。")
            return {"projects":[{"id":f.parent.name,"title":datafile(f)["title"]} for f in entries]}
        a.project=entries[0].parent.name
    book=project(a.project)
    if a.repair_status:
        with writer(book, "repair-status"):
            return check(book,True,a.full)
    return check(book,False,a.full)


if __name__ == "__main__":
    cli(main)
