"""Confirmed style, character voice, and near-term plans. Keep editorial data out of prompts."""
import argparse
import json
import re
from common import (ROOT, atomic, canonical, cli, datafile, encode, ident, need, now, project, safe)
from lock import writer
from providers import protect


def phrase(text,limit=600):
    need(isinstance(text,str) and text.strip() and len(text)<=limit,"写作约定或举例为空或过长。")
    return text.strip()


def change_pref(items,row,op):
    need(isinstance(row,dict) and set(row)<={"key","text","replaces","drop"},"偏好字段无效。")
    key=ident(row["key"])
    prior=items.get(key)
    if prior:
        need(row.get("replaces")==prior["source"],"同一偏好已有明确约定，核对来源后再替换。")
    else:
        need("replaces" not in row,"被替换的偏好已不存在。")
    if "drop" in row:
        need(row["drop"] is True and prior and "text" not in row,"移除偏好须指向现有约定。")
        del items[key]
    else:
        items[key]={"text":phrase(row["text"]),"source":ident(op)}


def profile(root=ROOT):
    file=safe(root/"author"/"profile.json")
    if not file.exists():
        return {"seq":0,"items":{},"events":{}}
    p=datafile(file)
    rebuilt={}
    need(p["seq"]==len(p["events"]),"跨书偏好序号不一致。")
    for key,event in p["events"].items():
        change_pref(rebuilt,event["preference"],key)
    need(rebuilt==p["items"],"跨书偏好与历史不一致。")
    return p


def update_profile(r,root=ROOT):
    """Separate from any individual story. Only an explicit cross-book request belongs here."""
    protect(json.dumps(r,ensure_ascii=False))
    need(set(r)=={"expected","id","quote","scope","preference"} and r["scope"]=="all_books",
         "跨书偏好需要单独的 all_books 范围和明确原话。")
    quote=phrase(r["quote"],2000)
    need(re.search(r"每一?[本部个篇](书|作品|小说|故事)|所有(的)?(书|作品|小说|故事)|跨(书|作品)|各本书|全局|通用偏好",quote),
         "请先核对作者确实要把要求用于其他作品。")
    key=ident(r["id"])
    folder=safe(root/"author")
    folder.mkdir(parents=True,exist_ok=True)
    with writer(folder,key):
        p=profile(root)
        if key in p["events"]:
            need(p["events"][key]["digest"]==canonical(r),"同名偏好操作已有不同记录。")
            return {"replayed":True,"seq":p["seq"]}
        need(r["expected"]==p["seq"],"请先读取最新跨书偏好。")
        change_pref(p["items"],r["preference"],key)
        p["seq"]+=1
        p["events"][key]=dict(at=now(),quote=quote,digest=canonical(r),preference=r["preference"])
        atomic(folder/"profile.json",encode(p))
        return {"replayed":False,"seq":p["seq"]}


def validate_voice(v):
    need(isinstance(v,dict) and set(v)<={"focus","rhythm","humor","emotion","samples","avoid","arc"},
         "人物表达档案字段无效。")
    for k in ("focus","rhythm","humor","emotion","arc"):
        if k in v or k in {"focus","rhythm"}:
            phrase(v.get(k))
    for k in ("samples","avoid"):
        words=v.get(k,[])
        need(isinstance(words,list) and len(words)<=20,"样句和避用词用短列表。")
        for text in words:
            phrase(text,200)
    need(v.get("samples"),"至少给出一句能体现人物声音的样句。")


def validate_plan(plan,clues):
    need(isinstance(plan,dict) and set(plan)<={"near","later","payoffs"},"滚动计划字段无效。")
    seen=set()
    for field in ("near","later","payoffs"):
        need(isinstance(plan.get(field,[]),list),"计划的各项均为数组。")
    for r in plan.get("near",[]):
        n=r["chapter"]
        need(set(r)<={"chapter","goal","turn","carry","question","friction","pov"}
             and type(n) is int and n>0 and n not in seen,"近章目标不能重复或使用无效章号。")
        seen.add(n)
        for k in {"goal","turn","carry"} | (set(r)-{"chapter"}):
            phrase(r.get(k))
    for r in plan.get("later",[]):
        need(set(r)=={"direction","trigger"},"远期只保留方向和重新考虑的触发条件。")
        phrase(r["direction"])
        phrase(r["trigger"])
    used=set()
    for r in plan.get("payoffs",[]):
        need(set(r)=={"clue","by","intent"} and r["clue"] in clues and r["clue"] not in used and
             type(r["by"]) is int and r["by"]>0, "请核对伏笔编号、重复项和复核章节。")
        used.add(r["clue"])
        phrase(r["intent"])


def validate(path,value):
    need(isinstance(value,dict) and set(value)=={"preferences","voices","rolling"},"创作资料结构不完整。")
    for key,row in value["preferences"].items():
        ident(key)
        need(set(row)=={"text","source"},"偏好须保留已确认的来源。")
        phrase(row["text"])
        ident(row["source"])
    for who,v in value["voices"].items():
        phrase(who,80)
        validate_voice(v)
    validate_plan(value["rolling"],{r["id"] for r in datafile(path/"foreshadows.json")})


def load(path):
    f=safe(path/"craft.json")
    value=datafile(f) if f.exists() else {"preferences":{},"voices":{},"rolling":{}}
    validate(path,value)
    return value


def update(path,patch,op):
    need(isinstance(patch,dict) and patch and set(patch)<={"preferences","voices","rolling"},
         "创作资料只接受本书偏好、人物声音和滚动计划。")
    dest=safe(path/"craft.json")
    value=datafile(dest) if dest.exists() else {"preferences":{},"voices":{},"rolling":{}}
    touched=set()
    for pref in patch.get("preferences",[]):
        need(pref["key"] not in touched,"同一个偏好不能在同一次修改中更新两遍。")
        touched.add(pref["key"])
        change_pref(value["preferences"],pref,op)
    for who,voice in patch.get("voices",{}).items():
        if voice is None:
            need(who in value["voices"],"未登记这个人物。")
            del value["voices"][who]
        else:
            value["voices"][who]=voice
    if "rolling" in patch:
        value["rolling"]=patch["rolling"]
    validate(path,value)
    atomic(dest,encode(value))


def preferences(path,s,chapter,root):
    active={}
    overrides=[]
    def add(key,text,scope,source):
        old=active.get(key)
        if old and old["text"]!=text:
            overrides.append({"key":key,"overridden":old,"by":scope})
        active[key]={"key":key,"text":text,"scope":scope,"source":source}
    for scope,values in (("跨书",profile(root)["items"]),("本书",load(path)["preferences"])):
        for key,row in values.items():
            add(key,row["text"],scope,row["source"])
    for i,r in enumerate(s["scoped_prefs"]):
        if r["scope"]==f"chapter:{chapter}" and s["batches"][r["batch"]]["status"]!="revoked":
            add(r.get("key",f"local_{i}"),r["text"],"本章",r["batch"])
    return {"confirmed":list(active.values()),"overrides":overrides}


def brief(book,s,chapter,pov=None,*,hints=False):
    """Private planning view. Never pass this result wholesale to a model or reader."""
    from snapshot import edition
    from journey import timeline
    need(type(chapter) is int and chapter>0, "请输入正文章号。")
    path=edition(book,s["revision"])
    value=load(path)
    rolling=value["rolling"]
    clues={r["id"]:r for r in datafile(path/"foreshadows.json")}
    due=[r for r in rolling.get("payoffs",[]) if r["by"]<=chapter and clues[r["clue"]]["status"]!="resolved"]
    tasks=sorted(rolling.get("near",[]),key=lambda r:r["chapter"])
    voices=value["voices"]
    result={"revision":s["revision"],"chapter":chapter,
            "author_only":True,**preferences(path,s,chapter,book.parent.parent),
            "voices":{pov:voices[pov]} if pov and pov in voices else ({} if pov else voices),
            "this_chapter":next((r for r in tasks if r["chapter"]==chapter),None),
            "next_planned":[r for r in tasks if r["chapter"]>chapter],
            "later":rolling.get("later",[]),"check_clues":due,
            "refresh_outline":not any(r["chapter"]>chapter for r in tasks)}
    if hints:
        result["unconfirmed"]=[{"operation":e["id"],"chapter":e.get("chapter"),"hint":t}
                               for e in timeline(book,s) for t in e["trace"].get("preference_hints",[])]
    return result


def main():
    from check_state import read,validate as check_book
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",nargs="?")
    p.add_argument("chapter",nargs="?",type=int)
    p.add_argument("--voice")
    p.add_argument("--hints",action="store_true")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--profile",action="store_true")
    group.add_argument("--author-update")
    a=p.parse_args()
    if a.author_update:
        return update_profile(datafile(a.author_update))
    if a.profile:
        return {k:v for k,v in profile().items() if k!="events"}
    book=project(a.project)
    s=read(book)
    check_book(book,s)
    return brief(book,s,a.chapter if a.chapter is not None else s["last_final"]+1,a.voice,hints=a.hints)


if __name__=="__main__":
    cli(main)
