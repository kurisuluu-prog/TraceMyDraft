import json
from support import *
from scene import prepare


class Sequences(Case):
    def test_idea_rollback_and_redo(self):
        self.send("idea","blue",text="改成蓝色")
        self.send("plan","adopt",quote="采用蓝色",adopt="blue",changes=dict(decisions="采用蓝色"))
        self.assertEqual(self.state["ideas"][0]["status"],"adopted")
        self.send("rollback","undo",quote="还原",revision="r000")
        self.assertEqual(self.state["ideas"][0]["status"],"candidate")
        self.send("rollback","redo",quote="再采用",revision="r001")
        self.assertEqual(self.state["ideas"][0]["status"],"adopted")

    def test_hidden_correction_supersedes_outdated_belief(self):
        self.first()
        self.send("plan","hidden",quote="她悄悄得知真相",changes={
            "decisions":"愿望使钟停摆。阿岑提前得知真相。",
            "knowledge":[dict(id="correct",who="阿岑",state="已纠正",text="谜底不可公开",method="信件",
                              at=20003,say=False,public=False,chapter=0,basis="阿岑提前得知真相",replaces="seen")]})
        self.assertIn("表在门外",str(prepare(self.book,2,"阿岑",20002)))
        scene=prepare(self.book,2,"阿岑",20003)
        self.assertFalse(scene["input"]["scene"]["fields"]["CharacterContext"])

    def test_full_five_chapter_archive_and_revert(self):
        self.send("plan","set",quote="正式字数测试",changes={"story":{"target_words_per_chapter":5000,
                                                               "tolerance_percent":0}})
        self.grant("five",1,5,"连写五章，逐章检查后直接定稿",after_check=True,finalize_quote="逐章检查后直接定稿")
        for n in range(1,6):
            txt=(("甲乙丙丁戊。"*20+"\n\n")*50).strip()
            key=f"d{n}"
            self.send("draft",key,chapter=n,batch="five",title=f"长度验证{n}",text=txt,continuity="仅测试容量。")
            changes={"clues":[{"id":"thread","text":"留下一条线索","status":"planted","chapter":1,
                               "quote":"甲乙丙","block":1}]} if n==1 else {}
            if n==5:
                changes={"clues":[{"id":"thread","text":"揭开线索","status":"resolved","chapter":5,
                                   "resolution":"回收验证","quote":"甲乙丙","block":50}]}
            self.send("finalize",f"f{n}",approval="five",items=[self.item(key)],changes=changes)
            self.assertEqual(check(self.book)["last_final"],n)
        path=edition(self.book,self.state["revision"])
        self.assertEqual(sum(r["words"] for r in datafile(path/"chapters.json")),25000)
        self.assertEqual(datafile(path/"foreshadows.json")[0]["status"],"resolved")
        self.send("rollback","previous",revision="r005",quote="回到第四章")
        self.assertEqual(check(self.book,full=True)["last_final"],4)
        self.assertEqual(datafile(edition(self.book,"r005")/"foreshadows.json")[0]["status"],"planted")

    def test_examples_and_case_collisions(self):
        self.send("note","handOff",next="第二章")
        with self.assertRaises(Invalid):
            self.send("note","handoff",next="第一章")
        scratch=self.base/"example"
        for line in textfile(ROOT/"workflows/保存与版本.md").splitlines():
            if line.startswith('{"kind":'):
                submit(scratch,json.loads(line))
        self.assertEqual(check(scratch)["last_final"],1)
