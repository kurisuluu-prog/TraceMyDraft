"""Exact quote patches with immutable narration. Paragraphs count nonblank lines from one."""
import argparse
import re

from common import cli, datafile, digest, ident, need, project, textfile
from para_index import blocks
from snapshot import edition

QUOTED=re.compile(r'“[^“”\n]*”|「[^「」\n]*」|『[^『』\n]*』|"[^"\n]*"')


def spans(line):
    return [(m.start()+1,m.end()-1) for m in QUOTED.finditer(line)]


def original(book,d):
    from check_state import draft_file
    path=draft_file(book,d)
    need(digest(path.read_bytes())==d["sha256"],"原稿已发生变化。")
    return textfile(path)


def selection(text,guard):
    need(isinstance(guard,dict) and set(guard)<={"source","paragraphs","quotes"},
         "对白范围只接受原稿、段号和可选的引语序号。")
    ident(guard["source"])
    keep=guard["paragraphs"]
    lines=blocks(text)
    need(isinstance(keep,list) and keep and all(type(i) is int and 1<=i<=len(lines) for i in keep)
         and len(set(keep))==len(keep),"段号无效或重复。")
    quotes=guard.get("quotes",{})
    need(isinstance(quotes,dict) and set(quotes)<={str(i) for i in keep},"引语所在段超出范围。")
    allowed=set()
    for i in keep:
        line=lines[i-1]["text"]
        matches=spans(line)
        rest=QUOTED.sub("",line)
        need(matches and not re.search('[“”「」『』"]',rest),f"第 {i} 段没有可安全替换的成对引号。")
        wanted=quotes.get(str(i),list(range(1,len(matches)+1)))
        need(isinstance(wanted,list) and wanted and all(type(j) is int and 1<=j<=len(matches) for j in wanted)
             and len(set(wanted))==len(wanted),f"第 {i} 段的引语序号无效。")
        allowed.update((i,j) for j in wanted)
    return allowed


def ensure_source(book,s,guard,n):
    key=ident(guard["source"])
    current=s["active"].get(str(n))
    if not current and n<=s["last_final"]:
        current=datafile(edition(book,s["revision"])/"chapters.json")[n-1]["draft_id"]
    need(current==key and s["drafts"][key]["chapter"]==n,"请核对本章最新草稿或当前定稿，不能修改过期版本。")
    text=original(book,s["drafts"][key])
    selection(text,guard)
    return text


def patch_dialogue(text,guard,edits):
    allowed=selection(text,guard)
    need(isinstance(edits,list) and edits,"须给出替换台词。")
    replacements={}
    for e in edits:
        need(isinstance(e,dict) and set(e)=={"paragraph","quote","text"},"请提供段号、引语序号及替换内容。")
        key=e["paragraph"],e["quote"]
        need(all(type(x) is int for x in key) and key in allowed and key not in replacements,
             "替换超出允许范围或重复。")
        value=e["text"]
        need(isinstance(value,str) and value.strip() and len(value.splitlines())==1
             and not re.search('[“”「」『』"\\r\\n]',value),"替换台词只填引号内正文，不可加入新的引号或分段。")
        replacements[key]=value
    result=[]
    i=0
    for line in text.splitlines(keepends=True):
        if line.strip():
            i+=1
            for j,(start,stop) in reversed(list(enumerate(spans(line),1))):
                if (i,j) in replacements:
                    line=line[:start]+replacements[i,j]+line[stop:]
        result.append(line)
    return "".join(result)


def compare(before,after,guard):
    allowed=selection(before,guard)
    a,b=before.splitlines(keepends=True),after.splitlines(keepends=True)
    if len(a)!=len(b):
        return {"changed":[],"outside":[],"shape_changed":True,"ok":False}
    changed=[]
    outside=[]
    i=0
    for left,right in zip(a,b):
        if left.strip():
            i+=1
        if left==right:
            continue
        l,r=spans(left),spans(right)
        if not left.strip() or not right.strip() or len(l)!=len(r) or not l:
            outside.append(i)
            continue
        u=v=0
        for j,((start,end),(new_start,new_end)) in enumerate(zip(l,r),1):
            if left[u:start]!=right[v:new_start]:
                outside.append(i)
            old=left[start:end]
            new=right[new_start:new_end]
            if old!=new:
                if (i,j) not in allowed or not new.strip() or re.search('[“”「」『』"]',new):
                    outside.append(i)
                else:
                    changed.append({"paragraph":i,"quote":j})
            u,v=end,new_end
        if left[u:]!=right[v:]:
            outside.append(i)
    return {"changed":changed,"outside":sorted(set(outside)),"shape_changed":False,
            "ok":bool(changed) and not outside}


def verify_edit(before,after,guard):
    result=compare(before,after,guard)
    need(not result["shape_changed"],"只改对白时不能增删段落或空行。")
    need(not result["outside"],f"第 {result['outside']} 段改到了引号外文字、引号结构或未授权台词。")
    need(result["changed"],"没有改动指定的对白。")
    return result["changed"]


def inspect_text(text):
    result=[]
    for b in blocks(text):
        line=b["text"]
        for j,(start,end) in enumerate(spans(line),1):
            result.append({"paragraph":b["id"],"quote":j,"text":line[start:end]})
    return result


def main():
    from check_state import read,validate
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("source")
    p.add_argument("--compare")
    p.add_argument("--paragraphs",type=int,nargs="+")
    a=p.parse_args()
    book=project(a.project)
    s=read(book)
    validate(book,s)
    before=s["drafts"][ident(a.source)]
    old=original(book,before)
    if not a.compare:
        return inspect_text(old)
    new=s["drafts"][ident(a.compare)]
    need(new["chapter"]==before["chapter"],"只能比较同一章的稿件。")
    return compare(old,original(book,new),{"source":a.source,"paragraphs":a.paragraphs})


if __name__=="__main__":
    cli(main)
