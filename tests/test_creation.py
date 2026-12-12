import json
from support import *
from scene import prepare
from check_vars import render
from count_words import count, limits, measure
from para_index import numbered
from verify_prompts import verify


class Creation(Case):
    def test_A_opening_and_candidate(self):
        self.send("idea","maybe",text="国王翻出了一份旧誓约。")
        self.grant("trial",quote=OPENING)
        self.write(1,"sample",CH1.splitlines()[0],sample=True)
        self.send("plan","keep",quote="保留门槛，别让国王出场。",
                  reviewed={"1":"sample"},changes={"decisions":"保留门槛，国王暂不出场。"})
        v=edition(self.book,self.state["revision"])
        self.assertNotIn("旧誓约",textfile(v/"decisions.md"))
        self.assertEqual(check(self.book,full=True)["last_final"],0)
        self.approve(["sample"])
        with self.assertRaisesRegex(Invalid,"试读片段"):
            self.send("finalize","wrong",approval="yes",items=[self.item("sample")])

    def test_B_finalize_then_delayed_replay(self):
        req=self.first()
        self.assertEqual(check(self.book)["last_final"],1)
        self.send("note","later",next="改第二章")
        before=self.state
        self.assertTrue(submit(self.book,req)["replayed"])
        self.assertEqual(self.state,before)
        self.assertEqual(len(before["versions"]),2)
        with self.assertRaisesRegex(Invalid,"输入不同"):
            submit(self.book,dict(req,next="改动"))

    def test_changed_text_requires_fresh_consent(self):
        self.grant("g")
        self.write(1,"one")
        self.approve()
        self.grant("g2",quote="把闹钟改成怀表。")
        self.write(1,"two",CH1.replace("闹钟","怀表"))
        with self.assertRaisesRegex(Invalid,"定稿授权"):
            submit(self.book,self.finish_request())

    def test_range_review_and_batch(self):
        self.grant("all",1,2,quote="连写两章，检查完直接定稿。",after_check=True,finalize_quote="检查完直接定稿。")
        self.write(1,"one")
        self.write(2,"two",CH2)
        items=[self.item("one"),dict(self.item("two"),summary="木匠排除了门框。")]
        with self.assertRaisesRegex(Invalid,"核查未通过"):
            self.send("finalize","did",approval="all",items=[items[0],dict(items[1],passed=False)])
        self.assertEqual(self.state["last_final"],0)
        self.send("finalize","did",approval="all",items=items)
        self.assertEqual(check(self.book,full=True)["last_final"],2)

    def test_F_batch_handoff(self):
        self.grant("three",1,3,"连写三章，第二章少点笑料",mode="reader",
                   preferences=[{"chapter":2,"text":"少点笑料"}])
        self.write(1,"one")
        self.assertEqual(prepare(self.book,2,"阿岑",20001)["preferences_to_review"],["少点笑料"])
        self.write(2,"two",CH2)
        scene=prepare(self.book,3,"阿岑",30001)
        self.assertEqual(scene["remaining"],[3])
        self.assertEqual(scene["preferences_to_review"],[])
        self.assertEqual(scene["previous_draft_to_review"],"two")
        self.write(3,"threeDraft",CH3)
        self.assertEqual(self.state["mode"],"director")
        self.assertEqual(self.state["last_final"],0)
        self.assertEqual(len(self.state["active"]),3)
        with self.assertRaisesRegex(Invalid,"试写授权"):
            self.send("draft","four",batch="three",chapter=4,title="第四",text="不得继续")
        with self.assertRaisesRegex(Invalid,"定稿授权"):
            submit(self.book,self.finish_request())

    def test_revocation(self):
        self.grant("g",1,3,"连写三章")
        self.write(1,"one")
        self.send("revoke","stop",quote="先停")
        self.assertIsNone(self.state["grant"])
        self.assertEqual(self.state["active"],{"1":"one"})

    def test_count_and_index(self):
        self.assertEqual(count("你 A 1,？🙂！"),3)
        self.assertEqual(limits(5000),(4500,5500))
        for n in [4500,5500]:
            self.assertEqual(measure("文"*n,5000,10,False)["words"],n)
        for n in [4499,5501]:
            with self.assertRaises(Invalid):
                measure("文"*n,5000,10,False)
        self.assertEqual(numbered("甲\n\n乙"),"[1] 甲\n\n[2] 乙")

    def test_prompt_metadata(self):
        self.assertEqual(verify()["variables"],57)
        self.assertIn("试读",render("chapter_summary",{"values":{"ChapterContent":"试读"}}))
        with self.assertRaisesRegex(Invalid,"ChapterContent"):
            render("chapter_summary",{"values":{}})
        values={"Title":"试","ChapterNum":1,"ChapterTitle":"题","ChapterOutline":"纲","ChapterContent":"甲\n\n乙"}
        self.assertIn("[2] 乙",render("memory_update",{"values":values}))

    def test_visibility_every_text_slot(self):
        rows=datafile(ROOT/"prompts/variables.json")
        for template in ["chapter_writing","chapter_revision","chapter_segment_revision","transition_smoothing"]:
            fields={row["name"]:[dict(text="准许",audience=["阿岑"],at=2,allowed=True),
                                 dict(text="不公开",audience=["国王"],at=2,allowed=True),
                                 dict(text="未来",audience=["阿岑"],at=4,allowed=True),
                                 dict(text="未审核",audience=["阿岑"],at=1)]
                    for row in rows if template in row["templates"] and row["name"]!="ChapterNum"
                    and not row["name"].startswith("TargetWords")}
            req=dict(scene=dict(pov="阿岑",at=3,fields=fields),values=dict(ChapterNum=2))
            result=render(template,req)
            self.assertIn("准许",result)
            for token in ("不公开","未来","未审核","{{."):
                self.assertNotIn(token,result)
            req["values"]["ChapterTitle"]="未筛选"
            with self.assertRaises(Invalid):
                render(template,req)
