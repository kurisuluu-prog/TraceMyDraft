from support import *
from critique import report, scan
from dialogue import verify_edit, inspect_text, compare
from journey import timeline

ORIGINAL="""木匠来时，钟停了。

“这门用了四十年。”他说，“该换了。”

“那就不是门槛的问题。”木匠说。

“劳驾，签个名。”"""
GUARD=dict(source="wood",paragraphs=[2,3],quotes={"2":[2]})
EDIT=dict(paragraph=2,quote=2,text="拆一个工，装回去另算。")


class Editing(Case):
    def ready(self):
        self.grant("old")
        self.write(1,"wood",ORIGINAL)
        self.grant("edit",quote="只改木匠两句对白。",guard=GUARD)

    def test_intrusions_and_exact_edits(self):
        self.ready()
        correct=ORIGINAL.replace("该换了。",EDIT["text"])
        for bad in [correct.replace("他说","他说道"),correct.replace("这门","这扇门"),
                    correct.replace("木匠说。","木匠说，“照算。”"),correct.replace("签个名","请签字"),
                    correct.replace("。\n\n","。\n",1),correct.replace("，钟","。钟"),ORIGINAL]:
            with self.assertRaises(Invalid):
                self.write(1,"bad",bad)
        self.assertEqual(self.state["active"]["1"],"wood")
        with self.assertRaisesRegex(Invalid,"不可改变"):
            self.write(1,"wider",correct,guard={**GUARD,"paragraphs":[2,3,4]})
        for replacements in [[EDIT,EDIT],[{**EDIT,"quote":1}],[{**EDIT,"text":"另算。\n新段落"}]]:
            with self.assertRaises(Invalid):
                self.send("draft","bad",title="门",chapter=1,batch="edit",edits=replacements)
        self.send("draft","wood2",title="门",chapter=1,batch="edit",edits=[EDIT])
        self.assertEqual(textfile(self.book/self.state["draft"]["path"]),correct+"\n")
        self.assertEqual(self.state["draft"]["changed_quotes"],[{"paragraph":2,"quote":2}])
        self.assertEqual(timeline(self.book,self.state)[-1]["drafts"],["wood2","wood"])
        with self.assertRaisesRegex(Invalid,"过期"):
            self.grant("stale",guard=GUARD)
        check(self.book,full=True)

    def test_select_old_draft_without_finalizing(self):
        self.ready()
        self.send("draft","wood2",title="门",chapter=1,batch="edit",edits=[EDIT])
        self.approve(["wood2"])
        with self.assertRaisesRegex(Invalid,"当前"):
            self.send("select","switch",draft="wood",current="missing",quote="还是原来那版")
        self.send("select","switch",draft="wood",current="wood2",quote="还是原来那版")
        self.assertEqual(self.state["draft"]["id"],"wood")
        self.assertIsNone(self.state["finalize_grant"])
        self.assertEqual(self.state["last_final"],0)
        self.assertEqual(timeline(self.book,self.state)[-1]["drafts"],["wood2","wood"])
        check(self.book,full=True)

    def test_dialogue_on_current_final(self):
        self.first()
        guard=dict(source="one",paragraphs=[4])
        self.grant("edit",guard=guard)
        self.write(1,"fixed",CH1.replace("怎么还不来吃饭","早饭呢"))
        self.assertEqual(self.state["last_final"],1)
        self.assertEqual(textfile(edition(self.book,self.state["revision"])/"chapters/0001.md").strip(),CH1)
        check(self.book,full=True)

    def test_straight_quotes_and_japanese(self):
        txt='“甲。”\n「乙。」\n"丙。"\n『丁。』'
        self.assertEqual(len(inspect_text(txt)),4)
        guard=dict(source="t",paragraphs=[1,2,3,4])
        self.assertEqual(len(verify_edit(txt,txt.replace("丙","戊"),guard)),1)
        result=compare(txt,txt.replace("「乙。」","“乙。”"),guard)
        self.assertEqual(result["outside"],[2])
        with self.assertRaises(Invalid):
            verify_edit("“没结束","“另一个",dict(source="bad",paragraphs=[1]))

    def test_evidence_and_review(self):
        self.ready()
        cue=dict(axis="人物声音",paragraph=3,quote="不是门槛的问题",
                 reading="这句谁说都行。",suggestion="让他先问按哪只钟算钱。",example="按走的那只钟算。")
        trace=dict(topic="木工的习惯",draft="wood",review=[cue])
        for bad in [dict(quote="这里没有"),dict(paragraph=9),dict(axis="打分")]:
            with self.assertRaises(Invalid):
                self.send("review","no",trace={**trace,"review":[{**cue,**bad}]})
        self.send("review","check1",agent="审读人",trace=trace)
        self.assertEqual(report(self.book,self.state,"wood")["reviews"][0]["by"],"审读人")
        self.assertEqual(self.state["active"],{"1":"wood"})
        check(self.book,full=True)

    def test_local_cues_are_grounded(self):
        txt="他进了屋。\n“拆门半个工时。”\n看了看钟。\n“这半个工时照算。”\n“再加半个工时。”\n他意识到天亮了。"
        cues=scan(txt,{"avoid":["照算"]})["cues"]
        self.assertEqual(cues[0]["quote"],"半个工时")
        self.assertEqual(cues[0]["paragraphs"],[2,4,5])
        self.assertEqual({c["axis"] for c in cues},{"重复","套话","人物声音"})
        self.assertEqual(scan("“半个工时，半个工时，半个工时。”")["cues"],[])
