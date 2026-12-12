"""Exercise the packaged workflow without the original source tree or chat."""
import json
import subprocess
import zipfile
from support import *
from export_bundle import export
from common import atomic


class Transfer(Case):
    def command(self,folder,*cmd,stdin=None,ok=True):
        completed=subprocess.run([sys.executable,"-B","-X","utf8",*cmd],cwd=folder,
                                 input=json.dumps(stdin,ensure_ascii=False) if stdin else None,
                                 capture_output=True,encoding="utf-8",timeout=45)
        if ok:
            self.assertEqual(completed.returncode,0,completed.stderr)
            return json.loads(completed.stdout)
        self.assertNotEqual(completed.returncode,0)
        return completed.stderr

    def test_portable_revisions_restricted_handoff(self):
        self.first()
        self.grant("trial",2,2,"先写第二章")
        self.write(2,"wood",CH2)
        self.send("feedback","ambiguous",trace={"topic":"木匠","draft":"wood",
            "turns":[{"role":"author","form":"原话","text":"这句读起来像是在背书。"}],
            "preference_hints":["这次可能想让人物更市井。"]})
        self.send("review","r",agent="编辑甲",trace={"topic":"台词","draft":"wood","links":["ambiguous"],
            "review":[{"axis":"人物声音","paragraph":2,"quote":"该换了。","reading":"这句谁都能说。",
                       "suggestion":"讲清木工的实际考虑。"}]})
        self.grant("edit",2,2,"只改木匠第二句",guard=dict(source="wood",paragraphs=[2],quotes={"2":[2]}))
        parent=self.state
        raw_first=(edition(self.book,parent["revision"])/"chapters/0001.md").read_bytes()
        atomic(self.book/"journey/unlisted.json",b"NOT_FOR_EXPORT")
        for with_trail in (False,True):
            name="history" if with_trail else "lean"
            path=self.base/(name+".zip")
            folder=self.base/name
            export(self.book,"handoff",path,with_trail=with_trail)
            with zipfile.ZipFile(path) as archive:
                self.assertNotIn(b"NOT_FOR_EXPORT",b"".join(archive.read(f) for f in archive.namelist()))
                archive.extractall(folder)
            book=folder/"projects/demo"
            state=self.command(folder,"tools/check_state.py","--full")
            self.assertEqual(state["remaining"],[2])
            self.assertEqual(state["active"],{"2":"wood"})
            rows=self.command(folder,"tools/journey.py","demo","--chapter","2")
            self.assertEqual("背书" in str(rows),with_trail)
            self.assertNotIn("愿望",str(self.command(folder,"tools/scene.py","demo","2","木匠","20001")))
            job=dict(kind="draft",id="wood2",expected=state["seq"],chapter=2,title="木匠",batch="edit",
                     agent="编辑乙",edits=[dict(paragraph=2,quote=1,text="越界台词")],
                     trace=dict(topic="计费",links=["r"],turns=[
                         dict(role="agent",form="摘要",text="换成木匠自己关心的事。")]))
            self.assertIn("范围",self.command(folder,"tools/commit_revision.py","demo","-",stdin=job,ok=False))
            job["edits"][0].update(quote=2,text="拆下来另算。")
            self.command(folder,"tools/commit_revision.py","demo","-",stdin=job)
            revised=self.command(folder,"tools/check_state.py","--full")
            self.assertEqual(revised["active"],{"2":"wood2"})
            self.assertFalse(revised["remaining"])
            self.assertEqual(textfile(book/"drafts/0002-wood2.md").strip(),CH2.replace("该换了。","拆下来另算。"))
            self.assertEqual((edition(book,parent["revision"])/"chapters/0001.md").read_bytes(),raw_first)
            self.command(folder,"tools/bookshelf.py","--with-trail")
            html=textfile(folder/"output/本机书架/demo.book.html")
            self.assertIn("拆下来另算。",html)
            self.assertEqual("背书" in html,with_trail)
            self.command(folder,"tools/reader.py","demo","public.html")
            self.assertNotIn("拆下来另算。",textfile(folder/"public.html"))
        self.assertEqual(self.state,parent)
        check(self.book,full=True)
