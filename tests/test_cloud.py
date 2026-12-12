"""Offline contract tests. Never read the user's credentials or make a real network connection."""
import json
from unittest.mock import patch
from types import SimpleNamespace
from support import *
import cloud_writer as cloud
import providers
from common import atomic, digest

TOKEN="sk-" + "testOnly"*4
SPEC={"provider":"kimi","model":"kimi-k2.6","max_tokens":400}
RESULT={"text":"瓶子里装着一阵风。","usage":{"total_tokens":50},"reported_model":"kimi-k2.6"}


class Cloud(Case):
    def setUp(self):
        super().setUp()
        self.cred=self.enterContext(patch.object(cloud,"get_key",return_value=TOKEN))
        self.post=self.enterContext(patch.object(cloud,"request",return_value=RESULT))
        self.enterContext(patch("http.client.HTTPSConnection",side_effect=AssertionError("no network")))

    def setup_order(self):
        self.grant("remote",quote="请用 Kimi 试写第一章",writer=SPEC)
        return dict(id="w1",expected=self.state["seq"],batch="remote",chapter=1,title="风",
                    sample=True,max_chars=300,brief="写失物招领，留白。",next="仅本机的备注。")

    def test_uses_only_explicit_service_variable(self):
        env={"TRACEMYDRAFT_KIMI_API_KEY":TOKEN, "TRACEMYDRAFT_DEEPSEEK_API_KEY":TOKEN+"Y",
             "OPENAI_API_KEY":TOKEN+"Z"}
        with patch.object(providers, 'os', SimpleNamespace(environ=env)), patch("builtins.open",side_effect=AssertionError):
            self.assertEqual(providers.get_key("kimi"),TOKEN)
            self.assertEqual(providers.get_key("deepseek"),TOKEN+"Y")
            with self.assertRaisesRegex(Invalid,"TRACEMYDRAFT_OPENAI_API_KEY"):
                providers.get_key("openai")
            with self.assertRaises(Invalid):
                providers.get_key("anything")
        bad = {"TRACEMYDRAFT_KIMI_API_KEY":"bad"}
        with patch.object(providers, 'os', SimpleNamespace(environ=bad)):
            with self.assertRaises(Invalid):
                providers.get_key("kimi")

    def test_forbidden_inputs(self):
        for name in (".env", ".env.local", "demo.secret", "token.key", "credentials.json"):
            with self.assertRaises(Invalid):
                textfile(self.base/name)
            with self.assertRaises(Invalid):
                atomic(self.base/name,"不应写入")
        for item in ["我"+TOKEN, "api_key: sensitive", {"api_key":"injected"}]:
            with self.assertRaisesRegex(Invalid,"凭据"):
                self.send("note","bad",next=item)
        self.assertNotIn(TOKEN,textfile(self.book/"project.json"))

    def test_only_named_provider_and_authorized_action(self):
        for spec in [SPEC,{**SPEC,"url":"https://example.invalid"},{**SPEC,"max_tokens":0},
                     {**SPEC,"provider":"unregistered"}]:
            with self.assertRaises(Invalid):
                self.grant("no",writer=spec)
        with self.assertRaisesRegex(Invalid,"拒绝"):
            self.grant("never",quote="不要再让 Kimi 写了",writer=SPEC)
        with self.assertRaisesRegex(Invalid,"定稿"):
            self.grant("bad",quote="Kimi 试写",writer=SPEC,after_check=True,finalize_quote="写完就定")
        self.grant("local")
        with self.assertRaisesRegex(Invalid,"未授权"):
            cloud.execute(self.book,dict(id="wrong",expected=2,batch="local"))
        self.post.assert_not_called()

    def test_preview_send_repeat_and_credit(self):
        r=self.setup_order()
        preview=cloud.execute(self.book,r)
        self.cred.assert_not_called()
        self.post.assert_not_called()
        self.assertNotIn(r["next"],str(preview))
        self.assertEqual(preview["host"],"api.moonshot.cn")
        with self.assertRaisesRegex(Invalid,"本地替写"):
            self.write(1,"mine")
        for change in [{"brief":"另一个故事"},{"model":"different"},{"text":"自写"},{"expected":0},
                       {"sample":False},{"pending":"not list"},{"brief":TOKEN}]:
            with self.assertRaises(Invalid):
                cloud.execute(self.book,{**r,**change},preview["approve"])
        self.post.assert_not_called()
        self.assertEqual(cloud.execute(self.book,r,preview["approve"])["state"],"saved")
        self.assertEqual(cloud.execute(self.book,r,preview["approve"])["state"],"already_saved")
        self.assertEqual(self.state["draft"]["origin"]["writer"],SPEC)
        self.assertEqual(self.state["draft"]["origin"]["usage"]["total_tokens"],50)
        self.assertEqual(textfile(self.book/self.state["draft"]["path"]).strip(),RESULT["text"])
        self.assertNotIn(TOKEN,str(self.state))
        self.assertNotIn(r["brief"],str(self.state))
        self.assertIsNone(self.state["finalize_grant"])
        check(self.book,full=True)
        self.post.assert_called_once()

    def test_recover_after_commit_blocked_no_second_send(self):
        r=self.setup_order()
        seal=cloud.execute(self.book,r)["approve"]
        with patch.object(cloud,"submit",side_effect=Invalid("写入中断")):
            with self.assertRaisesRegex(Invalid,"写入中断"):
                cloud.execute(self.book,r,seal)
        self.assertFalse((self.book/".write.lock").exists())
        self.assertEqual(datafile(self.book/".cloud/remote-0001.json")["state"],"received")
        self.assertEqual(cloud.execute(self.book,r,seal)["state"],"saved")
        self.post.assert_called_once()
        self.cred.assert_called_once()
        check(self.book,full=True)

    def test_ambiguous_billing_block_even_with_another_id(self):
        r=self.setup_order()
        self.post.side_effect=Invalid("网络中断")
        with self.assertRaisesRegex(Invalid,"网络中断"):
            cloud.execute(self.book,r,cloud.execute(self.book,r)["approve"])
        for req in [r,{**r,"id":"w2"}]:
            with self.assertRaisesRegex(Invalid,"重复计费"):
                cloud.execute(self.book,req,cloud.execute(self.book,req)["approve"])
        self.assertIsNone(self.state["draft"])
        self.post.assert_called_once()

    def test_overlimit_and_tampered_receipt(self):
        r={**self.setup_order(),"max_chars":1}
        seal=cloud.execute(self.book,r)["approve"]
        with self.assertRaisesRegex(Invalid,"长度"):
            cloud.execute(self.book,r,seal)
        slot=self.book/".cloud/remote-0001.json"
        obj=datafile(slot)
        obj["result"]["text"]="假"
        atomic(slot,json.dumps(obj))
        with self.assertRaisesRegex(Invalid,"已变化"):
            cloud.execute(self.book,r,seal)
        self.post.assert_called_once()
        self.assertIsNone(self.state["draft"])

    def test_chapter_visibility_no_history(self):
        r=self.setup_order()
        rows=datafile(ROOT/"prompts/variables.json")
        fields={row["name"]:[dict(text="可用资料",audience=["甲"],at=2,allowed=True),
                             dict(text="未获许可",audience=["甲"],at=2,allowed=False),
                             dict(text="未发生",audience=["甲"],at=5,allowed=True),
                             dict(text="幕后内容",audience=["乙"],at=1,allowed=True)]
                for row in rows if "chapter_writing" in row["templates"] and
                row["name"]!="ChapterNum" and not row["name"].startswith("TargetWords")}
        del r["brief"],r["max_chars"]
        r.update(template="chapter_writing",sample=False,input=dict(
            scene=dict(pov="甲",at=3,fields=fields),values=dict(ChapterNum=1)))
        msg=str(cloud.execute(self.book,r)["messages"])
        self.assertIn("可用资料",msg)
        for token in ("未获许可","未发生","幕后内容","Kimi 试写",r["next"],TOKEN):
            self.assertNotIn(token,msg)
        self.post.assert_not_called()

    def template_job(self,op,chapter,batch,template="chapter_writing",before=None):
        fields={row["name"]:[dict(text=before if before and row["name"]=="OriginalContent" else "可见内容",
                                  audience=["阿岑"],at=2,allowed=True)]
                for row in datafile(ROOT/"prompts/variables.json") if template in row["templates"]
                and row["name"]!="ChapterNum" and not row["name"].startswith("TargetWords")}
        return dict(id=op,expected=self.state["seq"],batch=batch,chapter=chapter,title="门槛",template=template,
                    input=dict(scene=dict(pov="阿岑",at=3,fields=fields),values=dict(ChapterNum=chapter)))

    def test_batch_requires_actual_prior_and_stops_at_limit(self):
        self.grant("batch",1,2,quote="用 Kimi 写两章",writer=SPEC)
        first=self.template_job("w1",1,"batch")
        self.post.return_value={**RESULT,"text":CH1}
        with self.assertRaisesRegex(Invalid,"提前"):
            cloud.execute(self.book,{**first,"continuity":"还未看到的情节"})
        cloud.execute(self.book,first,cloud.execute(self.book,first)["approve"])
        self.assertEqual(check(self.book)["review_next"],"w1")
        second=self.template_job("w2",2,"batch")
        with self.assertRaisesRegex(Invalid,"先核对"):
            cloud.execute(self.book,second)
        with self.assertRaisesRegex(Invalid,"草稿"):
            self.send("continuity","read",draft="w1",batch="batch",sha256="x",continuity="接上门槛")
        self.send("continuity","read",draft="w1",batch="batch",
                  sha256=self.state["draft"]["sha256"],continuity="只留本地的报修记录")
        self.assertFalse(check(self.book)["review_next"])
        second=self.template_job("w2",2,"batch")
        preview=cloud.execute(self.book,second)
        self.assertNotIn("只留本地的报修记录",str(preview))
        self.post.return_value={**RESULT,"text":CH2}
        cloud.execute(self.book,second,preview["approve"])
        self.assertEqual(self.post.call_count,2)
        self.assertIsNone(self.state["grant"])
        self.assertEqual(self.state["draft"]["previous"],"w1")
        self.assertEqual(self.state["drafts"]["w1"]["continuity"],"只留本地的报修记录")
        with self.assertRaisesRegex(Invalid,"未授权"):
            cloud.execute(self.book,self.template_job("w3",3,"batch"))
        check(self.book,full=True)

    def test_guarded_cloud_revision_and_no_hidden_viewpoint(self):
        self.grant("base")
        self.write(1,"old")
        self.grant("rev",quote="Kimi 只改这一句",writer=SPEC,guard={"source":"old","paragraphs":[4]})
        with self.assertRaisesRegex(Invalid,"原稿"):
            cloud.execute(self.book,self.template_job("no",1,"rev","chapter_revision"))
        r=self.template_job("new",1,"rev","chapter_revision",CH1)
        r["input"]["scene"]["pov"]="未公开"
        with self.assertRaisesRegex(Invalid,"人物视角"):
            cloud.execute(self.book,r)
        r["input"]["scene"]["pov"]="阿岑"
        preview=cloud.execute(self.book,r)
        self.assertIn("第4段第1处",str(preview))
        self.post.return_value={**RESULT,"text":CH1.replace("怎么还不来吃饭","早饭呢")}
        cloud.execute(self.book,r,preview["approve"])
        self.post.assert_called_once()
        self.assertEqual(self.state["draft"]["changed_quotes"],[dict(paragraph=4,quote=1)])
        check(self.book,full=True)

    def test_sample_cannot_trigger_paid_continuation(self):
        self.grant("snippet")
        self.write(1,"fragment",sample=True)
        self.grant("next",2,2,quote="用 Kimi 写第二章",writer=SPEC,continue_from="fragment")
        with self.assertRaisesRegex(Invalid,"试读片段"):
            cloud.execute(self.book,self.template_job("w2",2,"next"))
        self.cred.assert_not_called()
        self.post.assert_not_called()

    def test_response_and_http_policy(self):
        def response(text,finish="stop"):
            return json.dumps({"choices":[{"finish_reason":finish,"message":{
                "content":text,"reasoning_content":"不可保存"}}],"usage":{"total_tokens":21,"extra":"不可保存"}})
        self.assertNotIn("不可保存",str(providers.parse(response("正文"),TOKEN)))
        for raw in [response("截断","length"),response(TOKEN),response("<think>思考</think>内容"),b"bad"]:
            with self.assertRaises(Invalid):
                providers.parse(raw,TOKEN)
        with patch.object(providers.http.client,"HTTPSConnection") as mock:
            conn=mock.return_value
            conn.getresponse.return_value.status=302
            with self.assertRaisesRegex(Invalid,"302"):
                providers.request(SPEC,providers.payload(SPEC,"任务","写作"),TOKEN)
            conn.request.assert_called_once()
            self.assertNotIn(TOKEN.encode(),conn.request.call_args.kwargs["body"])
            self.assertEqual(mock.call_args.args[0],"api.moonshot.cn")
            conn.close.assert_called_once()
        for name in providers.PROFILES:
            body=providers.payload({**SPEC,"provider":name},"职责","试写")
            self.assertEqual(len(body["messages"]),2)
            self.assertFalse(body["stream"])
            self.assertIn(400,body.values())
