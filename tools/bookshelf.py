"""Build a local, read-only shelf from the current books and open it only on the author's request."""
import argparse
from html import escape
import os
from urllib.parse import quote
from common import ROOT, atomic, cli, ident, need, safe
from reader import model,render

MARK="<!-- TraceMyDraft | generated private shelf -->"
DEMO = "../../examples/demo.html"


def publish(file,page):
    dest=safe(file)
    if dest.exists():
        with dest.open("rb") as f:
            need(f.read(len(MARK))==MARK.encode(),"书架里有同名的外部文件，已保留原件。")
    atomic(dest,MARK+"\n"+page)


def card(file,name,description):
    return (f'<a class="book" href="{quote(file)}"><div><h3>{escape(name)}</h3>'
            f'<p>{escape(description)}</p></div><span aria-hidden="true">↗</span></a>')


def build(root=ROOT,*,with_trail=False):
    out=safe(root/"output"/"本机书架")
    projects=safe(root/"projects")
    cards=[]
    for path in sorted(projects.glob("*/project.json")):
        book=safe(path).parent
        key=ident(book.name)
        data=model(book,studio=True,with_trail=with_trail)
        dest=out/(key+".book.html")
        publish(dest,render(data))
        chapters=len(data["chapters"])
        total=sum(len(c["versions"]) for c in data["chapters"])
        desc=f"{chapters} 章 · {total} 份稿件" if total else "已有设定，等第一段试读"
        cards.append(card(dest.name,data["title"],desc))
    examples=[]
    if safe(root/"examples"/"demo.html").is_file():
        examples.append(card(DEMO,"白沙渡","AI 生成的虚构示例 · 一张船票、三版台词。看看作者为什么改了主意。"))
    if not cards:
        cards.append("<p>把本项目文件夹交给能读写文件的 Agent，告诉它一个你想写的画面。<br>例如「读一下 AGENTS.md。帮我写一段夜班邮差收到自己来信的故事，先只给我试读。」</p>")
    example_area="<h2>独立演示</h2>"+"".join(examples) if examples else ""
    privacy="含私人交流、审稿与未公开草稿" if with_trail else "含未公开草稿，未附创作交流"
    html="""<!doctype html><html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>我的书架 · TraceMyDraft</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f6f0;color:#1c3830;font:16px/1.65 'Microsoft YaHei',sans-serif}
main{width:min(760px,calc(100% - 44px));margin:clamp(40px,10vh,105px) auto 60px}
header{padding-bottom:24px;border-bottom:1px solid #ccd5c9}
b{font:italic 20px Georgia,serif;color:#92502c}
h1,h2,h3{font-family:STSong,SimSun,serif;line-height:1.4;margin:0;letter-spacing:.06em}
h1{font-size:clamp(32px,4vw,48px);margin:16px 0 5px}
h2{font-size:19px;margin:32px 0 16px}
h3{font-size:23px;overflow-wrap:anywhere}
p,footer{margin:5px 0;color:#586960;font-size:14px}footer{margin-top:38px}
.book{padding:21px 25px;display:flex;align-items:center;gap:20px;justify-content:space-between;
color:inherit;text-decoration:none;background:#fffefa;border:1px solid #d9ded2;border-left:4px solid #226451;
border-radius:4px 12px 12px 4px;margin-bottom:13px}
.book span{font-size:24px;color:#92502c}.book:hover,.book:focus-visible{background:#e9f2e9}
</style></head>
<body><main><header><b>TraceMyDraft</b><h1>我的书架</h1>
<p>在这里读稿，回到对话里说说想改的地方。</p></header>
<h2>我的作品</h2>"""+ "".join(cards)+example_area+f"""
<footer>本机私用 · {privacy}。<br>书架是静态快照。作品更新后，再次双击“打开作者书架”即可刷新。</footer>
</main></body></html>
"""
    target=out/"index.html"
    publish(target,html)
    return target


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--open",action="store_true",help="用默认浏览器打开本机书架")
    p.add_argument("--with-trail",action="store_true",help="仅私用，生成包含完整对话轨迹的页面")
    args=p.parse_args()
    target=build(with_trail=args.with_trail)
    if args.open:
        if os.name=="nt":
            os.startfile(str(target))
        else:
            import webbrowser
            webbrowser.open(target.as_uri())
    return {"path":str(target),"private":True,"with_trail":args.with_trail}


if __name__=="__main__":
    cli(main)
