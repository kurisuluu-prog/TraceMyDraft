"""Local editorial cues and evidence-backed human or Agent observations, never an aesthetic score."""
import argparse
from collections import defaultdict
import re

from common import cli, ident, need, project
from dialogue import inspect_text, original
from para_index import blocks

AXES={
    "阅读兴趣":"读者此刻想知道什么，哪一个动作改变了预期？",
    "幽默":"笑点来自人物认真处理难题，还是在重复提醒读者这里好笑？",
    "情绪":"能从人物动作读出心情吗，哪句解释可以省？",
    "节奏":"连续两段是否做了同一件事，慢下来有没有新发现？",
    "人物声音":"遮掉说话人，还能分清是谁、想要什么吗？",
    "重复":"相同词句再次出现时，人物或局势有变化吗？",
    "套话":"把抽象判断换成一个能看见、听见的细节，会更好吗？",
    "章尾":"最后一笔改变了处境、留下问题，还是重复了结论？",
    "视角":"这一句的消息来源是谁，读者能否在这里得知？",
    "因果":"角色为何此刻行动，要为自己的选择付什么代价？"}
STOCK=re.compile(r"不由(?:自主)?(?:得)?|某种程度上|仿佛在诉说|显而易见|毋庸置疑|"
                 r"空气(?:仿佛|似乎)?凝固|他意识到|她意识到|嘴角(?:微微)?(?:上扬|勾起)|"
                 r"不是[^。！？\n]{1,32}[，,]而是")


def validate_review(book,d,notes):
    parts=blocks(original(book,d))
    need(isinstance(notes,list) and 1<=len(notes)<=40,"需要有原文证据的审稿意见。")
    for note in notes:
        need(isinstance(note,dict) and set(note)<={"axis","paragraph","quote","reading","suggestion","example"}
             and note["axis"] in AXES, "未知审稿维度。")
        i=note["paragraph"]
        quote=note["quote"]
        need(type(i) is int and 1<=i<=len(parts) and isinstance(quote,str)
             and 1<=len(quote)<=80 and quote.strip() and quote in parts[i-1]["text"],
             "审稿证据必须能在指定原稿段落中找到。")
        for field in ("reading","suggestion","example"):
            if field=="example" and field not in note:
                continue
            value=note[field]
            need(isinstance(value,str) and 0<len(value.strip())<=2000,"审读须说清阅读感受与修改建议。")


def repeated(utterances):
    found=defaultdict(set)
    for u in utterances:
        for phrase in re.findall(r"[\u3400-\u9fffA-Za-z0-9]{3,}",u["text"]):
            for start in range(len(phrase)-2):
                for size in range(3,min(12,len(phrase)-start)+1):
                    found[phrase[start:start+size]].add(u["paragraph"])
    candidates=[(phrase,sorted(group)) for phrase,group in found.items() if len(group)>=3
                or (len(group)>=2 and len(phrase)>=5)]
    chosen=[]
    for phrase,group in sorted(candidates,key=lambda x:(-len(x[1]),-len(x[0]),x[1],x[0])):
        if any(phrase in other and group==seen for other,seen in chosen):
            continue
        chosen.append((phrase,group))
        if len(chosen)>=8:
            break
    return chosen


def scan(text,voice=None):
    parts=blocks(text)
    spoken=inspect_text(text)
    cues=[]
    def cue(axis,quote,group,message):
        cues.append(dict(axis=axis,quote=quote,paragraphs=group,reading=message))

    for phrase,group in repeated(spoken):
        cue("重复",phrase,group,"多段对白用了同一短语。试着让第二次改变条件，第三次产生后果，再决定要不要保留复沓。")
    echoes=defaultdict(list)
    images=[]
    for b in parts:
        line=b["text"].strip()
        echoes[line].append(b["id"])
        if re.search(r"(?:像|仿佛|犹如|好似).{2,}",line):
            images.append(b["id"])
        marker=STOCK.search(line)
        if marker:
            cue("套话",marker[0],[b["id"]],"这里直接解释了感受或采用熟悉的句式。试读一次删去解释的版本。")
    for line,group in echoes.items():
        if len(line)>3 and len(group)>1:
            cue("重复",line[:32],group,"同一整段再次出现。确认它是不是有意安排的回声。")
    if len(images)>=2 and images[-1]-images[-2]==1:
        cue("节奏","相邻段落都有比喻",images[-2:],"若两个比喻都在收尾，试着只留一个，听听最后一句停在哪里。")
    if voice:
        for phrase in voice.get("avoid",[]):
            group=sorted({u["paragraph"] for u in spoken if phrase in u["text"]})
            if group:
                cue("人物声音",phrase,group,"与所选角色的避用词重合。先核对说话人和场景，再决定是否替换。")
    return {"paragraphs":len(parts),"utterances":len(spoken),"cues":cues[:24],
            "opening":parts[0]["text"][:90],"ending":parts[-1]["text"][-90:]}


def report(book,s,key,voice=None):
    from journey import timeline
    d=s["drafts"][ident(key)]
    notes=[]
    for row in timeline(book,s,draft=key):
        if row["kind"]=="review" and row["trace"].get("draft")==key:
            notes.extend(dict(entry,by=row["agent"],event=row["id"]) for entry in row["trace"]["review"])
    return {"draft":key,"chapter":d["chapter"],"source":d["sha256"],
            **scan(original(book,d),voice),"reviews":notes,"questions":AXES,
            "notice":"本地提示只定位值得回读的句子。审稿由 Agent 结合本章处境完成，作者决定是否改稿。"}


def main():
    from check_state import read,validate
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("draft",nargs="?")
    p.add_argument("--voice")
    a=p.parse_args()
    book=project(a.project)
    s=read(book)
    validate(book,s)
    key=a.draft or (s["draft"] or {}).get("id")
    need(key in s["drafts"],"请提供要审读的草稿编号。")
    voice=None
    if a.voice:
        from craft import load
        from snapshot import edition
        voice=load(edition(book,s["revision"]))["voices"].get(a.voice)
        need(voice,"未登记这个人物的说话方式。")
    return report(book,s,key,voice)


if __name__=="__main__":
    cli(main)
