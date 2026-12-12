"""Build the standalone, entirely fictional demo through the real draft and review APIs."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from check_state import read
from commit_revision import submit
from common import ROOT, atomic, cli, need, safe
from reader import model, render

MARK = "<!-- TraceMyDraft | fictional example only -->"
STORY = """停航第七年，白沙渡的售票窗前来了个买票的人。
一枚湿漉漉的五角钱从窗口推进来，边上有三道锉痕。林穗用指甲挨个摸过去。小时候，她怕父亲拿船钱买烟，家里每一枚硬币都做过记号。
“去哪儿？”
“回家。”
她低头拉开抽屉。最底下还剩一本蓝皮票簿，封面上歪歪扭扭写着她一年级时的名字。
“爸，你总算回来了。”
窗外，那条搁浅了七年的船，轻轻碰了一下石阶。"""


def example():
    """No existing project, conversation, account or network is consulted."""
    with TemporaryDirectory() as folder:
        book = Path(folder) / "ferry"

        def save(kind, key, **fields):
            seq = read(book)["seq"] if (book / "project.json").exists() else 0
            submit(book, dict(kind=kind, id=key, expected=seq, **fields))

        def allow(key, words, **extra):
            save("authorize", key, action="draft", quote=words,
                 **{"from": 1, "through": 1}, **extra)

        def write(key, batch, label, **extra):
            save("draft", key, title="一张船票", chapter=1, sample=True,
                 batch=batch, label=label, **extra)

        def line(role, text):
            return dict(role=role, form="原话", text=text)

        save("init", "start", story=dict(title="白沙渡", target_words_per_chapter=1800))
        allow("first", "试写一段父女重逢。渡口已经停航七年了。")
        write("home", "first", "父女相认", text=STORY,
              trace=dict(topic="停航的渡口，谁还来买票？", turns=[
                  line("author", "试写一段父女重逢。渡口已经停航七年了。"),
                  line("agent", "让她先认出一枚旧硬币，最后才叫他一声爸。")]))
        save("feedback", "silence", trace=dict(
            topic="她认出来了，还要叫他吗？", draft="home", chapter=1,
            turns=[line("author", "别叫爸了。她等了七年，总该有点怨气。"),
                   line("agent", "让她照旧卖票，借一句公事公办的话把人挡在窗外。")],
            before="开口相认", after="只谈船票", change_by="作者", outcome="转向",
            reason="她等了七年，总该有点怨气。", reason_from="作者说明",
            options=[dict(name="关窗", text="把硬币推回去，拉下窗板。", state="搁置"),
                     dict(name="照常售票", text="不抬头，只问他买什么票。", state="试写")]))
        allow("second", "按只谈船票的方向试一版。")
        write("oneway", "second", "照常售票",
              text=STORY.replace("爸，你总算回来了。", "还买单程的？"),
              trace=dict(topic="把七年藏进一个「还」字", links=["silence"],
                         decision="保留硬币与船的动作，先看问句的效果。"))
        save("review", "listen", agent="审读", trace=dict(
            topic="她还想让他再走吗？", chapter=1, draft="oneway",
            review=[dict(axis="情绪", paragraph=6, quote="还买单程的？",
                         reading="这句听得出怨气。她还有没有一点想留住他的意思？",
                         suggestion="试试由她来选票，把问句换成请求。")]))
        last = "只改她最后一句。她还是想让他回来的，别动其他地方。"
        allow("third", last, guard=dict(source="oneway", paragraphs=[6], quotes={"6": [1]}))
        write("returning", "third", "留一张回程票",
              edits=[dict(paragraph=6, quote=1, text="这回，买往返的吧。")],
              trace=dict(topic="从追问到挽留", links=["listen"], turns=[
                  line("author", last), line("agent", "把单程改成往返。她还在卖票，也给他留了下次。")],
                  before="追问他为什么走", after="希望他还会回来", change_by="作者",
                  outcome="转向", reason="她还是想让他回来的。", reason_from="作者说明"))
        save("review", "echo", agent="审读", trace=dict(
            topic="让船替他回答", chapter=1, draft="returning",
            review=[dict(axis="人物声音", paragraph=6, quote="这回，买往返的吧。",
                         reading="她没有叫爸，仍然是售票员的口气。一个「吧」字泄露了她的犹豫。",
                         suggestion="试着把「这回」读慢一点，听听她在等哪一句回答。"),
                    dict(axis="章尾", paragraph=7, quote="轻轻碰了一下石阶",
                         reading="最后应声的是船。这个动作也解释了她为什么还在渡口上班。",
                         suggestion="可以在这里停笔，把来人的回答留给读者。")]))
        data = model(book, studio=True, with_trail=True)
    # Illustrative times are part of the fiction. Never embed a machine's time zone.
    data["demo"] = True
    times = {}
    for n, event in enumerate(data["events"]):
        times[event["id"]] = event["at"] = f"2026-05-18T16:{10+2*n:02d}:00"
    for version in data["chapters"][0]["versions"]:
        version["at"] = times[version["id"]]
    return data


def page():
    return MARK + "\n" + render(example())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="生成或更新仓库里的虚构演示")
    args = parser.parse_args()
    dest = safe(ROOT / "examples" / "demo.html")
    source = page()
    if args.write:
        if dest.exists():
            need(dest.read_bytes().startswith(MARK.encode()), "已有其他文件，请先保留原件。")
        atomic(dest, source)
    need(dest.is_file() and dest.read_bytes() == source.encode(), "请运行 python tools/demo.py --write 更新演示。")
    return {"demo": "examples/demo.html", "fictional": True, "matches": True}


if __name__ == "__main__":
    cli(main)
