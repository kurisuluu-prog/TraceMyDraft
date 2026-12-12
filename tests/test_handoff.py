import json
import shutil
import subprocess
from support import *
from common import Invalid, atomic
from lock import acquire, inspect, release
from scene import prepare
from snapshot import knowledge


class Handoff(Case):
    def separate(self,*args,request=None,ok=True):
        cmd=[sys.executable,"-B","-X","utf8",*args]
        run=subprocess.run(cmd,cwd=self.base,input=json.dumps(request,ensure_ascii=False) if request else "",
                           capture_output=True,encoding="utf-8",timeout=30)
        if ok:
            self.assertEqual(run.returncode,0,run.stderr)
            return json.loads(run.stdout)
        return run

    def copy_tools(self):
        shutil.copytree(ROOT/"tools",self.base/"tools")
        (self.base/"projects").mkdir()
        self.book.rename(self.base/"projects"/"demo")
        self.book=self.base/"projects"/"demo"

    def test_C_clean_process_handoff_and_dialogue_diff(self):
        self.first()
        self.send("idea","oath",text="旧誓约")
        self.grant("trial",2,2,"试写第二章")
        self.write(2,"wood",CH2,next="只改木匠对白，保留门槛，阿岑不知原因。")
        self.copy_tools()
        first=edition(self.book,self.state["revision"])/"chapters/0001.md"
        before=first.read_bytes()
        state=self.separate("tools/check_state.py","demo")
        self.assertEqual(state["active"],{"2":"wood"})
        self.assertIn("只改木匠对白",state["next"])
        scene=self.separate("tools/scene.py","demo","2","阿岑","20001","--dialogue")
        text=json.dumps(scene,ensure_ascii=False)
        self.assertNotIn("愿望",text)
        self.assertNotIn("旧誓约",text)
        self.assertIn("表在门外",text)
        self.assertNotIn("表在门外",str(prepare(self.book,1,"阿岑",1)))
        self.assertNotIn("表在门外",str(prepare(self.book,2,"木匠",20001)))
        self.separate("tools/commit_revision.py","demo","-",request={
            "kind":"authorize","id":"edit","quote":"接着改第二章","action":"draft","from":2,"through":2,
            "expected":state["seq"]})
        revised=CH2.replace("该换了。","头一回听说它还管报时。")
        self.separate("tools/commit_revision.py","demo","-",request=self.request(
            "draft","new",chapter=2,batch="edit",title="木匠",text=revised))
        out=self.separate("tools/check_state.py","demo","--full")
        self.assertEqual(out["last_final"],1)
        self.assertEqual(out["active"],{"2":"new"})
        self.assertEqual(first.read_bytes(),before)
        self.assertEqual(textfile(self.book/self.state["drafts"]["wood"]["path"]).strip(),CH2)
        self.assertEqual(textfile(self.book/self.state["draft"]["path"]).strip(),revised)
        self.assertIsNone(self.state["finalize_grant"])

    def crash(self,point):
        self.grant("batch")
        self.write(1,"one")
        self.approve()
        req=self.finish_request()
        self.copy_tools()
        code="""import sys,os,json
sys.path.insert(0,'tools')
from common import project
from commit_revision import submit
submit(project('demo'),json.load(sys.stdin),hook=lambda where: os._exit(77) if where==sys.argv[1] else None)
"""
        child=self.separate("-c",code,point,request=req,ok=False)
        self.assertEqual(child.returncode,77,child.stderr)
        self.assertEqual(self.state["last_final"],int(point=="after"))
        # Only this test owns the subprocess and observed its actual exit.
        info=inspect(self.book)
        self.assertEqual(info["owner"],"done")
        with self.assertRaisesRegex(Invalid,"锁定"):
            submit(self.book,req)
        release(self.book,info["token"])
        if point=="after":
            with self.assertRaisesRegex(Invalid,"摘要过期"):
                check(self.book)
            self.separate("tools/check_state.py","demo","--repair-status")
        check(self.book,full=True)
        res=self.separate("tools/commit_revision.py","demo","-",request=req)
        self.assertEqual(res["replayed"],point=="after")
        self.assertEqual(self.state["last_final"],1)
        self.assertEqual(len(self.state["versions"]),2)
        check(self.book,full=True)

    def test_D_terminate_before_switch(self):
        self.crash("before")

    def test_D_terminate_after_switch(self):
        self.crash("after")

    def test_D_rollback_all_state_and_keep_work(self):
        self.first()
        self.grant("two",2,2,"写第二章")
        self.write(2,"next",CH2)
        active=self.state["revision"]
        self.send("rollback","undo",revision="r000",quote="退回开书时")
        self.assertEqual(check(self.book,full=True)["last_final"],0)
        self.assertEqual(self.state["active"],{})
        self.assertIsNone(self.state["grant"])
        self.assertIsNone(self.state["finalize_grant"])
        self.assertIn("next",self.state["drafts"])
        p=edition(self.book,"r000")
        self.assertEqual(datafile(p/"foreshadows.json"),[])
        self.assertEqual(knowledge(p),[])
        self.assertFalse((p/"chapters/0001.md").exists())
        self.send("rollback","redo",revision=active,quote="回到刚才的定稿")
        self.assertEqual(len(knowledge(edition(self.book,active))),2)
        self.assertEqual(check(self.book,full=True)["last_final"],1)

    def test_concurrent_edit_rejected_and_lock_owned(self):
        stale=self.request("note","old",next="旧消息")
        token=acquire(self.book,"other")["token"]
        with self.assertRaisesRegex(Invalid,"锁定"):
            submit(self.book,stale)
        with self.assertRaisesRegex(Invalid,"令牌"):
            release(self.book,"wrong")
        release(self.book,token)
        self.send("note","recent",next="最新消息")
        with self.assertRaisesRegex(Invalid,"基准已变化"):
            submit(self.book,stale)
        self.assertEqual(self.state["next"],"最新消息")

    def test_revision_requires_referencing_updated_evidence(self):
        self.first()
        self.grant("revise",quote="门槛换窗台")
        self.write(1,"window",CH1.replace("门槛","窗台"))
        self.approve(["window"],"ready")
        req=self.request("finalize","revise1",approval="ready",items=[self.item("window")])
        with self.assertRaisesRegex(Invalid,"影响分析"):
            submit(self.book,req)
        req.update(impact="改为窗台，阿岑的误解保留。",rechecked_through=1)
        with self.assertRaisesRegex(Invalid,"来源正文已变"):
            submit(self.book,req)
        self.assertEqual(check(self.book)["revision"],"r001")
        changes=self.finish_request()["changes"]
        changes["knowledge"]=changes["knowledge"][:1]
        changes["clues"][0]["text"]="窗台出现计时差"
        req["items"][0]["summary"]="阿岑误认窗台故障。"
        req["changes"]=changes
        submit(self.book,req)
        snap=edition(self.book,self.state["revision"])
        self.assertIn("窗台",textfile(snap/"chapters/0001.md"))
        self.assertEqual(check(self.book,full=True)["last_final"],1)

    def test_tamper_stops_approval(self):
        self.grant("trial")
        self.write(1,"one")
        atomic(self.book/self.state["draft"]["path"],"偷偷更改")
        with self.assertRaisesRegex(Invalid,"改动"):
            self.approve()

    def test_damaged_snapshot_cannot_be_used(self):
        self.first()
        atomic(edition(self.book,self.state["revision"])/"knowledge.md","改动")
        with self.assertRaisesRegex(Invalid,"不完整"):
            check(self.book)

    def test_status_repair_cannot_change_state(self):
        self.first()
        state=self.state
        atomic(self.book/"STATUS.md","旧指针")
        with self.assertRaisesRegex(Invalid,"摘要过期"):
            check(self.book)
        check(self.book,repair=True)
        self.assertEqual(self.state,state)
