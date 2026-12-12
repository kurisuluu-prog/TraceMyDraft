from support import *
from craft import brief,load,profile,update_profile
from common import atomic
from scene import prepare,reader_record
from export_bundle import contents

VOICE={"focus":"先算自己做了多少活。","rhythm":"两个短句，后一句说条件。",
       "humor":"认真计费产生反差。","emotion":"越急越客气。","samples":["按走的那只钟算。"],
       "avoid":["半个工时"],"arc":"从只看工单到愿意为人破一次例。"}
PLAN={"near":[dict(chapter=1,goal="叫醒她",turn="门外的钟在走",carry="报修单交给木匠"),
              dict(chapter=2,goal="修门",turn="拆完了还停",carry="门框放在廊下")],
      "later":[dict(direction="调查钟楼",trigger="两地同时发现钟停")],
      "payoffs":[dict(clue="door",by=2,intent="确认门槛能否解释故障")]}


class Craft(Case):
    def setUp(self):
        super().setUp()
        # Use the normal projects/ID subdirectory for private, per-workspace preferences.
        (self.base/"projects").mkdir()
        self.book=self.book.rename(self.base/"projects"/"demo")

    def plan(self,k,**patch):
        return self.send("plan",k,quote="这本书就用这个写法。",changes={"craft":patch})

    def test_pref_scopes_override_and_expiry(self):
        req=dict(id="global",scope="all_books",expected=0,quote="以后每本书都要少写比喻。",
                 preference=dict(key="imagery",text="少用比喻"))
        with self.assertRaises(Invalid):
            update_profile({**req,"quote":"我喜欢这一句。"},self.base)
        update_profile(req,self.base)
        self.assertTrue(update_profile(req,self.base)["replayed"])
        self.assertEqual(profile(self.base)["items"]["imagery"]["text"],"少用比喻")
        self.plan("pref",preferences=[dict(key="imagery",text="这本多写比喻")])
        self.grant("scoped",preferences=[dict(key="imagery",chapter=1,text="这一章不写比喻")])
        context=brief(self.book,self.state,1)
        self.assertEqual(context["confirmed"][0]["text"],"这一章不写比喻")
        self.assertEqual(len(context["overrides"]),2)
        self.assertEqual(prepare(self.book,1,"甲",1)["preferences_to_review"],["这一章不写比喻"])
        self.assertEqual(prepare(self.book,2,"甲",1)["preferences_to_review"],["这本多写比喻"])
        self.write(1,"one")
        self.approve()
        submit(self.book,self.finish_request())
        self.assertEqual(prepare(self.book,1,"甲",1)["preferences_to_review"],["这本多写比喻"])
        self.send("rollback","unplan",quote="退回所有设定前",revision="r000")
        self.assertEqual(prepare(self.book,1,"甲",1)["preferences_to_review"],["少用比喻"])
        update_profile({**req,"expected":1,"id":"forget","quote":"撤掉跨书比喻要求",
                        "preference":{"key":"imagery","replaces":"global","drop":True}},self.base)
        self.assertFalse(profile(self.base)["items"])
        check(self.book,full=True)

    def test_no_silent_overwrite_and_unconfirmed_isolated(self):
        self.send("feedback","firstTry",trace=dict(topic="节奏",turns=[
            {"role":"author","text":"这段太慢。","form":"原话"}],preference_hints=["也许偏爱快节奏"]))
        self.assertEqual(brief(self.book,self.state,1,hints=True)["unconfirmed"][0]["operation"],"firstTry")
        self.assertNotIn("快节奏",str(prepare(self.book,1,"甲",1)))
        self.plan("speed1",preferences=[dict(key="pace",text="节奏舒缓")])
        with self.assertRaisesRegex(Invalid,"核对来源"):
            self.plan("speed2",preferences=[dict(key="pace",text="加快")])
        self.plan("speed2",preferences=[dict(key="pace",text="加快",replaces="speed1")])
        self.assertEqual(brief(self.book,self.state,1)["confirmed"][0]["source"],"speed2")
        self.plan("speed3",preferences=[dict(key="pace",drop=True,replaces="speed2")])
        self.assertFalse(brief(self.book,self.state,1)["confirmed"])
        self.assertEqual(load(edition(self.book,"r001"))["preferences"]["pace"]["text"],"节奏舒缓")
        check(self.book,full=True)

    def test_rolling_voice_and_reversal(self):
        self.assertFalse((edition(self.book,"r000")/"craft.json").exists())
        with self.assertRaisesRegex(Invalid,"伏笔编号"):
            self.plan("noClue",rolling=PLAN)
        with self.assertRaisesRegex(Invalid,"样句"):
            self.plan("incomplete",voices={"木匠":{**VOICE,"samples":[]}})
        self.send("plan","setup",quote="按这一版修门。",
                  changes=dict(clues=[dict(id="door",text="门槛",status="planned")],
                               craft=dict(voices={"木匠":VOICE},rolling=PLAN)))
        first=brief(self.book,self.state,1,"木匠")
        self.assertEqual(first["voices"]["木匠"],VOICE)
        self.assertEqual(first["this_chapter"]["goal"],"叫醒她")
        self.assertFalse(first["check_clues"])
        self.assertFalse(first["refresh_outline"])
        second=brief(self.book,self.state,2,"船长")
        self.assertEqual(second["check_clues"][0]["clue"],"door")
        self.assertTrue(second["refresh_outline"])
        self.assertFalse(second["voices"])
        for word in ("破一次例","钟楼","报修单","半个工时"):
            self.assertNotIn(word,str(prepare(self.book,1,"木匠",10001)))
        self.plan("remove",voices={"木匠":None},rolling={})
        self.assertFalse(brief(self.book,self.state,2)["voices"])
        self.send("rollback","back",quote="恢复木匠",revision="r001")
        self.assertEqual(brief(self.book,self.state,1,"木匠"),first)
        self.assertIn("projects/demo/revisions/r001/craft.json",contents(self.book,"handoff"))
        check(self.book,full=True)

    def test_separate_reader_and_character_dates(self):
        req=dict(id="clock",who="木匠",state="事实",text="表走了。",method="亲见",
                 at=4,reader_at=11,say=True,public=True,chapter=0,basis="木匠见过表")
        self.send("plan","setup",quote="到门边再揭开",changes=dict(
            decisions="木匠见过表",knowledge=[req]))
        self.assertFalse(reader_record(self.book,1,10))
        self.assertNotIn("表走了",str(prepare(self.book,1,"木匠",10)))
        self.assertIn("表走了",reader_record(self.book,1,11)[0]["text"])
        self.assertIn("表走了",str(prepare(self.book,1,"木匠",11)))
        self.assertNotIn("表走了",str(prepare(self.book,1,"阿岑",11)))

    def test_profile_remains_local(self):
        req=dict(id="g",scope="all_books",expected=0,quote="我所有作品里都不要提红色雨伞",
                 preference=dict(key="prop",text="不写那种雨具"))
        update_profile(req,self.base)
        for mode in ("toolkit","handoff"):
            self.assertNotIn("author/profile.json",contents(self.book,mode))
