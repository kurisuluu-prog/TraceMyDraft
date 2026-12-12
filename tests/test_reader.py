from base64 import b64encode
from hashlib import sha256
import json
import re
from support import *
from common import atomic
from bookshelf import build,MARK
from export_bundle import contents
from reader import model,render,export


def embedded(html):
    return json.loads(html.split('<script id="book-data" type="application/json">')[1].split('</script>')[0])


class Reader(Case):
    def test_public_export_final_only(self):
        with self.assertRaises(Invalid):
            model(self.book)
        self.first()
        self.send("idea","secret",text="私下提案")
        self.grant("trial",2,2,quote="请写一段尚未公开的新稿")
        self.write(2,"wood",CH2)
        self.send("feedback","comment",trace=dict(topic="私人看法",draft="wood",
            turns=[dict(role="author",form="原话",text="这段的评论只留本机")]))
        public=render(model(self.book))
        data=embedded(public)
        self.assertFalse(data["studio"])
        self.assertEqual(len(data["chapters"]),1)
        self.assertEqual(data["chapters"][0]["versions"][0]["text"],CH1.splitlines())
        for term in ["私下提案","尚未公开的新稿","这段的评论只留本机","愿望使钟停摆","木匠跪下来","旧誓约"]:
            self.assertNotIn(term,public)
        with self.assertRaises(Invalid):
            model(self.book,with_trail=True)
        studio=render(model(self.book,studio=True))
        self.assertIn("木匠跪下来",studio)
        self.assertNotIn("这段的评论只留本机",studio)
        full=render(model(self.book,studio=True,with_trail=True))
        self.assertIn("这段的评论只留本机",full)
        self.assertNotIn("私下提案",full)
        self.assertNotIn("愿望使钟停摆",full)

    def test_unsafe_text_becomes_text_and_script_is_sealed(self):
        script='</script><script>alert("x")</script>'
        self.send("plan","change",quote="改题",changes=dict(story={"title":script}))
        self.grant("trial")
        self.write(1,"one",script+"\n@@TITLE@@")
        page=render(model(self.book,studio=True))
        self.assertNotIn(script,page)
        self.assertEqual(embedded(page)["title"],script)
        self.assertEqual(embedded(page)["chapters"][0]["versions"][0]["text"][1],"@@TITLE@@")
        raw=re.search(r"<script>(.*?)</script>",page,re.S)[1].encode()
        self.assertIn("sha256-"+b64encode(sha256(raw).digest()).decode(),page)
        self.assertIn("connect-src 'none'",page)
        for api in ("innerHTML","fetch(","XMLHttpRequest","localStorage","document.write("):
            self.assertNotIn(api,page)
        self.assertNotIn("http://",page)
        self.assertNotIn("https://",page)

    def test_alternates_focus_and_output_guard(self):
        self.grant("g1")
        self.write(1,"v1")
        self.grant("g2")
        self.write(1,"v2",CH1.replace("闹钟","挂钟"),label="新钟")
        dest=self.base/"a.html"
        result=export(self.book,dest,studio=True,focus="v1")
        self.assertTrue(result["studio"])
        data=embedded(textfile(dest))
        self.assertEqual(data["initial"],"v1")
        self.assertEqual(data["chapters"][0]["pick"],"v2")
        self.assertEqual(len(data["chapters"][0]["versions"]),2)
        with self.assertRaises(Invalid):
            export(self.book,dest,studio=True)
        with self.assertRaises(Invalid):
            export(self.book,self.base/"input.json",studio=True)
        with self.assertRaises(Invalid):
            model(self.book,studio=True,focus="no")

    def test_shelf_rebuild_does_not_change_project(self):
        (self.base/"projects").mkdir()
        self.book=self.book.rename(self.base/"projects"/"demo")
        self.send("discuss","d",trace={"topic":"一条私密讨论","turns":[
            {"role":"agent","form":"摘要","text":"待作者确认的版本。"}]})
        before=(self.book/"project.json").read_bytes()
        path=build(self.base,with_trail=True)
        self.assertIn("试验书",textfile(path))
        target=path.parent/"demo.book.html"
        self.assertIn("一条私密讨论",textfile(target))
        build(self.base,with_trail=False)
        self.assertNotIn("一条私密讨论",textfile(target))
        self.assertTrue(textfile(target).startswith(MARK))
        self.assertEqual(before,(self.book/"project.json").read_bytes())
        atomic(target,"已有同名文件")
        with self.assertRaises(Invalid):
            build(self.base)
        self.assertEqual(textfile(target),"已有同名文件")

    def test_portable_assets(self):
        for mode in ("toolkit","handoff"):
            files=contents(self.book,mode)
            for name in ("reader/app.js","reader/style.css","reader/page.tpl","tools/reader.py",
                         "打开作者书架.cmd","tools/bookshelf.py","tools/providers.py","tools/critique.py"):
                self.assertIn(name,files)
            self.assertFalse(any(name.endswith(".html") for name in files))
