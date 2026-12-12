"""Dialogue is local by default, replayable and distinguishable from the book's canon."""
import json
from support import *
from common import atomic,encode
from export_bundle import contents
from journey import timeline,sidecar
from scene import prepare


def turn(role, text, form="原话"):
    return {"role":role,"form":form,"text":text}


class Journey(Case):
    def test_turn_and_grounded_reconsideration(self):
        old=self.state
        self.send("discuss","d1",agent="A",trace=dict(topic="开头",chapter=1,
            turns=[turn("author","开头写一场雨。"),turn("agent","可以写成雾，先听见脚步。")],
            options=[dict(name="雨",text="窗外下雨。",state="备选"),
                     dict(name="雾",text="街巷里只听见脚步。",state="试写")],outcome="探讨"))
        req=self.request("feedback","d2",trace=dict(topic="开头的天气",chapter=1,
            turns=[turn("author","还是雾好，听不出是谁。"),turn("agent","建议把认人放到下一场。","摘要")],
            before="雨",after="雾",outcome="转向",reason="听不出是谁",reason_from="作者说明",
            preference_hints=["这次作者在意听觉线索"],links=["d1"]))
        submit(self.book,req)
        self.assertTrue(submit(self.book,req)["replayed"])
        for key in ("revision","grant","active","ideas","next","last_final"):
            self.assertEqual(old[key],self.state[key])
        rows=timeline(self.book,self.state,chapter=1,topic="开头",related="d2")
        self.assertEqual(["d1","d2"],[r["id"] for r in rows])
        self.assertEqual(rows[1]["previous"],self.state["operations"]["d1"]["trail"])
        self.assertEqual([r["id"] for r in timeline(self.book,self.state,focus="changes")],["d2"])
        self.assertEqual([r["id"] for r in timeline(self.book,self.state,focus="unused")],["d1"])
        self.assertEqual("摘要",rows[1]["trace"]["turns"][1]["form"])
        self.assertNotIn("听觉线索",str(prepare(self.book,1,"甲",9)["input"]))
        check(self.book,full=True)

    def test_reject_unattributed_or_invalid_discussion(self):
        t=dict(topic="语调",turns=[turn("agent","这场节奏有点慢。")])
        for patch in [dict(change_by="作者"),dict(links=["missing"]),dict(draft="unknown"),dict(outcome="转向"),
                      dict(outcome="采纳"),dict(reason="作者没说",reason_from="作者说明"),
                      dict(turns=[dict(role="agent",form="推理链",text="不应记录")]),
                      dict(thoughts="内部过程")]:
            with self.assertRaises(Invalid):
                self.send("discuss","invalid",trace={**t,**patch})
        with self.assertRaises(Invalid):
            self.send("feedback","invalid",trace=t)
        with self.assertRaises(Invalid):
            self.send("discuss","invalid",trace=t,changes={"decisions":"直接改决定"})
        self.assertEqual(self.state["seq"],1)
        self.assertEqual(len(list((self.book/"journey").glob("*.json"))),1)

    def test_draft_and_reversal(self):
        self.first()
        self.send("rollback","undo",quote="回到开头",revision="r000",
                  trace={"topic":"重来","links":["done"],"outcome":"撤回"})
        rows=timeline(self.book,self.state,related="undo")
        self.assertIn("one",[r["id"] for r in rows])
        self.assertEqual(rows[-1]["from_revision"],"r001")
        self.assertEqual(rows[-1]["revision"],"r000")
        self.assertEqual([r["id"] for r in timeline(self.book,self.state,draft="one")],
                         ["one","yes","done"])
        self.assertFalse(self.state["active"])
        check(self.book,full=True)

    def test_revisit_idea_only_on_request(self):
        self.send("idea","bottle",text="把海风装进瓶子。")
        self.send("discard","leave",idea="bottle",quote="先不用这个")
        normal=timeline(self.book,self.state,related="leave")
        self.assertEqual([r["id"] for r in normal],["bottle","leave"])
        self.assertNotIn("海风",str(normal))
        self.assertIn("海风",str(timeline(self.book,self.state,focus="unused")))
        self.assertNotIn("海风",str(prepare(self.book,1,"甲",1)))

    def test_omitted_and_private(self):
        self.grant("a",quote="不需要记下的特别原话",private=True)
        self.write(1,"one")
        for file in self.book.rglob("*"):
            if file.is_file():
                self.assertNotIn("特别原话".encode(),file.read_bytes())
        self.assertTrue(timeline(self.book,self.state)[1]["private"])

    def reopen(self,files,directory):
        root=self.base/directory
        for path,raw in files.items():
            if path.startswith("projects/"):
                atomic(root/path,raw)
        book=root/"projects/demo"
        check(book,full=True)
        return book

    def test_default_detached_and_explicit_full_copy(self):
        self.first()
        marker="旧桥下面开一朵红花"
        self.send("feedback","secret",trace=dict(topic="私密交流",draft="one",turns=[turn("author",marker)]))
        self.grant("g2",2,2,quote="Kimi 试写第二章"+marker,
                   writer=dict(provider="kimi",model="kimi-k2.6",max_tokens=300))
        atomic(self.book/".cloud/g2-0002.json",b"PRIVATE_RECEIPT")
        for mode in ("reader","handoff","toolkit"):
            files=contents(self.book,mode)
            self.assertFalse(any("/journey/" in f or "/.cloud/" in f for f in files))
            data=b"".join(raw for f,raw in files.items() if not f.startswith("tests/"))
            self.assertNotIn(marker.encode(),data)
            self.assertNotIn(b"PRIVATE_RECEIPT",data)
        with self.assertRaises(Invalid):
            contents(self.book,"reader",with_trail=True)
        detached=self.reopen(contents(self.book,"handoff"),"default")
        other=read(detached)
        self.assertFalse(other["grant"])
        self.assertTrue(all(row["omitted"] for row in timeline(detached,other)))
        submit(detached,dict(id="fresh",kind="note",expected=other["seq"],next="听反馈"))
        check(detached,full=True)
        full=self.reopen(contents(self.book,"handoff",with_trail=True),"full")
        self.assertIn(marker,str(timeline(full,read(full))))
        self.assertIsNone(read(full)["grant"])
        self.assertTrue(self.state["grant"])
        self.assertTrue(self.state["last_op"]["trail"])

    def test_tampering_orphan_and_legacy(self):
        s=self.state
        op=s["last_op"]
        f=sidecar(self.book,op)
        atomic(f.parent/"orphan.json",b"not an event")
        self.assertEqual(len(timeline(self.book,s)),1)
        raw=f.read_bytes()
        atomic(f,raw+b"\n")
        with self.assertRaisesRegex(Invalid,"轨迹"):
            check(self.book,full=True)
        atomic(f,raw)
        del op["trail"],s["operations"][op["id"]]["trail"]
        atomic(self.book/"project.json",encode(s))
        self.send("note","new",next="回看旧稿")
        rows=timeline(self.book,self.state)
        self.assertTrue(rows[0]["legacy"])
        self.assertEqual(rows[0]["trace"],{})
        self.assertIsNone(rows[1]["previous"])
        check(self.book,full=True)
