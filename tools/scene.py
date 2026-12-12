"""Prepare a conservative, reader-safe point-in-time view for the writing agent."""
import argparse
from check_state import check, read
from common import cli, datafile, need, project
from snapshot import edition, knowledge
from craft import preferences


def reader_record(book,chapter,at):
    """Reader observations are independent of the viewpoint character and can never inject prose."""
    need(type(chapter) is int and chapter>0 and type(at) is int and at>=0,"章节或时点无效。")
    s=read(book)
    path=edition(book,s["revision"])
    need(check(book)["seq"]==s["seq"],"进度已变化。")
    rows=[r for r in knowledge(path) if r["public"] and r["chapter"]<=chapter and
          r["state"] not in {"未公开","不知情"} and r.get("reader_at",r["at"])<=at]
    replaced={r.get("replaces") for r in rows}
    return [{"text":r["text"],"chapter":r["chapter"],"at":r.get("reader_at",r["at"])}
            for r in rows if r["id"] not in replaced]


def prepare(book, chapter, pov, at, dialogue=False):
    need(type(chapter) is int and chapter > 0 and type(at) is int and at >= 0 and pov.strip(), "缺少场景信息。")
    need(pov not in {"未公开","public"}, "不能用幕后信息代替人物视角。")
    current = check(book)
    s = read(book)
    need(s["seq"] == current["seq"], "进度已变化，请重试。")
    path = edition(book, s["revision"])
    story = datafile(path/"story.json")
    g = s["grant"]
    prefs=[row["text"] for row in preferences(path,s,chapter,book.parent.parent)["confirmed"]]
    facts = []
    replaced = set()
    for row in knowledge(path):
        if row["who"] != pov or row["chapter"]>chapter or row["at"]>at:
            continue
        if row.get("replaces"):
            replaced.add(row["replaces"])
        if not row["public"] or row.get("reader_at",0)>at or row["state"] in {"未公开","不知情"} or (dialogue and not row["say"]):
            continue
        facts.append(row)
    facts.sort(key=lambda row:row["at"])
    known = [{"text":f"{pov}（{r['state']}）：{r['text']}", "audience":[pov], "at":r["at"],
              "allowed":True} for r in facts if r["id"] not in replaced]
    prior = s["active"].get(str(chapter-1))
    if prior and not (g and (s["drafts"][prior]["batch"]==g["id"] or g["continue_from"]==prior)):
        prior=None
    return {"revision":s["revision"], "seq":s["seq"], "previous_draft_to_review":prior,
            "remaining":current["remaining"], "preferences_to_review":prefs,
            "input":{"values":{"ChapterNum":chapter, "TargetWords":story["target_words_per_chapter"]},
                     "percent":story["tolerance_percent"],
                     "scene":{"pov":pov, "at":at, "fields":{"CharacterContext":known}}}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("chapter",type=int)
    parser.add_argument("pov")
    parser.add_argument("at",type=int)
    parser.add_argument("--dialogue",action="store_true")
    parser.add_argument("--reader-known",action="store_true",help="单看当前读者已经获知的内容")
    a=parser.parse_args()
    if a.reader_known:
        return reader_record(project(a.project),a.chapter,a.at)
    return prepare(project(a.project),a.chapter,a.pov,a.at,a.dialogue)


if __name__=="__main__":
    cli(main)
