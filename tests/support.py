"""Fictional fixtures exclusively for sandbox acceptance tests."""
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_state import check, read
from commit_revision import submit
from common import Invalid, datafile, textfile
from snapshot import edition

OPENING = "写一名新船长。港口出发前，舱门两侧的时间不再同步。"
CH1 = """阿岑把第三只闹钟贴到耳边。没坏。她刚把它拎出卧舱，它就响了。
她退回门里。又停了。
她一只手伸进门里，另一只手伸到门外，两只表的秒针渐渐错开了。
“怎么还不来吃饭？”船长在被窝里问。
阿岑把报修单摊在膝盖上，郑重地把故障地点从卧舱改成了门槛。"""
CH2 = """木匠跪下来，摸了摸门槛。
“这门用了四十年。”他说，“该换了。”
阿岑把两只表摆在他面前。他把门摘下，拆了门框。门洞里光秃秃的，两只秒针依旧各走各的。
木匠在工单上划掉了门框，把笔递回给她。
她这才看见，他把钟表铺的地址写在了背面。"""
CH3 = """午饭前，钟表匠带来一笼鸽子。
“您不是修钟的吗？”
“是呀。所以我找了些不靠钟吃饭的。”
他拉开笼门，鸽子们一齐飞上窗台。只有一只落在船长的枕边，衔走了她昨天掉的袖扣。
阿岑追了两步。窗外，港口的钟楼上白茫茫一片。"""


class Case(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.book = self.base / "demo"
        self.start()

    def start(self):
        self.send("init", "begin", story={"title":"试验书", "target_words_per_chapter":100,
                                        "tolerance_percent":30, "writing_pov":"第三人称交替视角"})

    @property
    def state(self):
        return read(self.book)

    def request(self,kind,key,**extra):
        seq = self.state["seq"] if (self.book/"project.json").exists() else 0
        return dict(kind=kind,id=key,expected=seq,**extra)

    def send(self,kind,key,**extra):
        return submit(self.book,self.request(kind,key,**extra))

    def grant(self,key,start=1,end=1,quote="试写第一章",**more):
        return self.send("authorize",key,action="draft",quote=quote,**{"from":start,"through":end},**more)

    def write(self,n,key,txt=CH1,**more):
        return self.send("draft",key,chapter=n,title=["门槛","木匠","客人"][n-1],text=txt,
                         batch=self.state["grant"]["id"],continuity="阿岑仍不知情。",**more)

    def approve(self,targets=None,approval="yes"):
        return self.send("authorize",approval,action="finalize",targets=targets or ["one"],quote="就定这版")

    def finish_request(self):
        known = dict(id="seen",who="阿岑",state="事实",text="表在门外恢复走动。",method="亲自试验",
                     at=10001,say=True,public=True,chapter=1,block=1,quote="它就响了")
        secret = dict(id="hidden",who="未公开",state="未公开",text="愿望使钟停摆。",method="作者确认",
                      at=0,say=False,public=False,chapter=0,basis="愿望使钟停摆")
        return self.request("finalize","done",approval="yes",
                            items=[self.item("one")],
                            changes={"knowledge":[known,secret],"decisions":"愿望使钟停摆。",
                                     "clues":[dict(id="door",text="门槛出现计时差",chapter=1,
                                                   block=3,quote="秒针渐渐错开",status="planted")]})

    def item(self,key):
        return dict(draft=key,summary="阿岑误认门槛故障。",review="侍女视角，动作推进，没有公布谜底。",passed=True)

    def first(self):
        self.grant("batch")
        self.write(1,"one")
        self.approve()
        req=self.finish_request()
        submit(self.book,req)
        return req
