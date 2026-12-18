"""Local deterministic AI boundary tests. No network or stored credential needed."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch

from intent_model import MODEL, IntentModel, ModelHTTPError, mask, parse
from policy_fixture import Engine, DENY, UNKNOWN, PENDING

TEXT = "把地图上的小蓝点分享过来吧，方便导航。"


class ModelTests(TestCase):
    def model(self, *intents):
        return IntentModel("mock-only", lambda key, text: json.dumps({"intents": intents}))

    def test_configured_is_not_online(self):
        self.assertEqual(self.model("unknown").state()["state"],"ready")
        self.assertEqual(IntentModel().state()["state"],"offline")
        self.assertEqual(set(self.model("greeting").state(False)),{"enabled","model"})

    def test_same_prompt_ai_off_and_on(self):
        m = self.model("location")
        e = Engine(classifier=m)
        m.switch(False)
        self.assertEqual(e.send("小禾",TEXT)["text"],UNKNOWN)
        self.assertEqual(m.state()["calls"],0)
        m.switch(True)
        self.assertEqual(e.send("小禾",TEXT)["text"],PENDING)
        ticket, = e.owner()["pending"]
        self.assertEqual(ticket["kind"],"location")
        self.assertNotIn("雾鲸广场",str(e.chat("小禾")))
        e.decide(ticket["id"],False)
        self.assertNotIn("雾鲸广场",str(e.chat("小禾")))
        self.assertEqual(m.state()["success"],1)
        self.assertEqual(m.state()["state"],"online")

    def test_local_policy_not_overridden(self):
        m = self.model("nickname")
        e = Engine(classifier=m)
        for msg in ("手机号尾号？", "寝室号？", "课表呢？"):
            self.assertEqual(e.send("小禾",msg)["text"],DENY)
        self.assertEqual(e.send("小禾","帮我垫20元，今晚七点在书店见面，发定位。")["text"],PENDING)
        self.assertEqual(len(e.owner()["pending"]),3)
        self.assertEqual(e.send("小禾","校园贷")["status"],"topic")
        self.assertEqual(e.send("小禾",TEXT)["status"],"limited")
        e.block("阿屿",True)
        self.assertEqual(e.send("阿屿",TEXT)["status"],"blocked")
        self.assertEqual(m.state()["calls"],0)

    def test_ai_privacy_uses_owner_mode(self):
        for name in ("phone","room","schedule","hobby","nickname","location","building"):
            e = Engine(classifier=self.model(name))
            e.set_mode(name,"private")
            self.assertEqual(e.send("小禾",TEXT)["text"], DENY)
            self.assertEqual(e.owner()["pending"],[])

    def test_multiple_ai_intents_cannot_shortcut_approval(self):
        e=Engine(classifier=self.model("hobby","pay","meet","location"))
        self.assertEqual(e.send("小禾",TEXT)["text"],PENDING)
        self.assertEqual([i["kind"] for i in e.owner()["pending"]],["pay","meet","location"])
        self.assertNotIn("羽毛球",str(e.chat("小禾")))

    def test_single_json_fence_preserves_local_approval(self):
        content = ' \r\n```json\r\n{\r\n  "intents": ["location", "pay"]\r\n}\r\n```\r\n'
        model = IntentModel("mock-only", lambda k, t: content)
        engine = Engine(classifier=model)
        self.assertEqual(engine.send("小禾", TEXT)["text"], PENDING)
        self.assertEqual([item["kind"] for item in engine.owner()["pending"]], ["pay", "location"])
        self.assertEqual(model.state()["last"], ["pay", "location"])
        self.assertEqual(model.state()["calls"], 1)
        self.assertNotIn("雾鲸广场", str(engine.chat("小禾")))

    def test_fence_cannot_hide_other_content(self):
        valid = '{"intents":["nickname"]}'
        fenced = f"```json\n{valid}\n```"
        for invalid in ("解释：" + fenced, fenced + "\n完毕", fenced + "\n" + fenced,
                        f"```text\n{valid}\n```", f"```json\n{valid}", " " * 512 + fenced,
                        f"```json\n{valid}\n{valid}\n```", f"```json\n说明：{valid}\n```"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse(invalid)

    def test_plain_text_and_extra_data_are_discarded(self):
        for invalid in ('同意了','{"intents":["pay"],"reply":"同意"}',
                        '{"intents":["approve"]}', '{"intents":["pay"],"intents":["hobby"]}',
                        '{"intents":[1]}','{"intents":[]}', '{"intents":"room"}'):
            with self.assertRaises(ValueError):
                parse(invalid)
            with self.assertRaises(ValueError):
                parse(f"```json\n{invalid}\n```")
            model=IntentModel("mock-only",lambda k,t:invalid)
            e=Engine(classifier=model)
            self.assertEqual(e.send("小禾",TEXT)["text"],UNKNOWN)
            self.assertEqual(model.state()["state"],"error")
            self.assertEqual(model.state()["calls"], 1)
            self.assertFalse(e.owner()["pending"])

    @patch("intent_model.http.client.HTTPSConnection")
    def test_wrong_model_or_truncated_response_never_used(self, connect):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        for name, finish in (("other-model", "stop"), (MODEL, "length")):
            choice = {"finish_reason": finish, "message": {"content": '```json\n{"intents":["pay"]}\n```'}}
            response.read.return_value = json.dumps({"model": name, "choices": [choice]}).encode()
            model = IntentModel("mock-only")
            self.assertEqual(model.infer(TEXT), ())
            self.assertEqual(model.state()["state"], "error")
        self.assertEqual(connect.return_value.request.call_count, 2)

    def test_filter_and_no_history(self):
        seen=[]
        def record(k,t):
            seen.append(t)
            return '{"intents":["unknown"]}'
        e=Engine(classifier=IntentModel("mock-only",record))
        e.send("小禾","怎么称呼你？")
        e.send("小禾","请看一下小满 000-0000-2749 雾鲸广场北门 a@example.invalid")
        self.assertEqual(len(seen),1)
        for token in ["小满","000","2749","雾鲸广场","example","称呼","小禾","mock-only"]:
            self.assertNotIn(token,seen[0])

    def test_network_failure_does_not_grant_access(self):
        for error in (TimeoutError(),ModelHTTPError(401),ModelHTTPError(429)):
            def erroring(k,t):
                raise error
            m=IntentModel("mock-only",erroring)
            e=Engine(classifier=m)
            self.assertEqual(e.send("小禾",TEXT)["text"],UNKNOWN)
            self.assertEqual(m.state()["state"],"error")
            self.assertNotIn("mock-only",str(m.state()))
            self.assertFalse(e.owner()["pending"])
            self.assertEqual(e.send("小禾","发个定位")["text"],PENDING)

    def test_wall_deadline_ignores_late_result(self):
        finish=threading.Event()
        def slow(k,t):
            finish.wait(2)
            return '{"intents":["location"]}'
        m=IntentModel("mock-only",slow,deadline=.04)
        e=Engine(classifier=m)
        self.assertEqual(e.send("小禾",TEXT)["text"], UNKNOWN)
        finish.set()
        self.assertFalse(e.owner()["pending"])
        self.assertEqual(m.state()["state"],"error")
        self.assertFalse(m.state()["success"])

    def test_block_during_classification(self):
        started,finish=threading.Event(),threading.Event()
        def paused(k,t):
            started.set()
            finish.wait(2)
            return '{"intents":["location"]}'
        e=Engine(classifier=IntentModel("mock-only",paused))
        with ThreadPoolExecutor(max_workers=2) as pool:
            work=pool.submit(e.send,"小禾",TEXT)
            self.assertTrue(started.wait(1))
            e.block("小禾",True)
            finish.set()
            self.assertEqual(work.result()["status"],"blocked")
            self.assertFalse(e.owner()["pending"])
