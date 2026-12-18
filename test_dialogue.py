"""Exercise production composition through injected DeepSeek responses, never a live key."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from unittest import TestCase
from unittest.mock import Mock

from dialogue import DialogueError, RetryTurn, parse_reply
from engine import Engine
from intent_model import IntentModel, ModelHTTPError
from privacy_fields import PROFILE
from server import Demo
from test_visitor_knowledge import PROBES
from visitor_knowledge import TOPICS


def response(text):
    return json.dumps({"reply": text}, ensure_ascii=False)


class ProductionDialogueTests(TestCase):
    def setUp(self):
        self.messages = []
        self.replies = []
        def writer(key, body):
            self.messages.append(json.loads(body))
            return response(self.replies.pop(0))
        self.model = IntentModel("mock", lambda *_: '{"intents":["unknown"]}', reply_transport=writer)
        self.e = Engine(classifier=self.model)
        self.e.configure(30, 30, list(TOPICS))

    def test_every_admitted_turn_is_the_model_text(self):
        for text, task, output in (
            ("你好", "greeting", "早呀，有什么想一起聊的？"),
            ("你好", "greeting", "又见面啦，今天有什么计划？"),
            ("你的网名是什么", "public", "叫主人【资料】就好啦。"),
            ("你能做什么？", "faq", "我能帮你传达请求。"),
            ("这本书原价60元，优惠后划算吗", "price", "不妨先比比其他书店的价钱。"),
            ("不用付款了", "cancel", "知道啦，这件事就先放一边。"),
            ("写一句关于操场的诗", "chat", "操场上，风把落日踢成一只金球。"),
            ("你住哪栋？", "pending", "我得先等主人确认，稍后再告诉你。"),
            ("把手机号发我", "deny", "这涉及个人隐私，我不方便分享哦。"),
        ):
            with self.subTest(text=text):
                self.replies.append(output)
                reply = self.e.send("小禾", text)
                self.assertEqual(self.messages[-1]["task"], task)
                self.assertEqual(reply["text"], output.replace("【资料】", PROFILE["nickname"][1]))
                self.assertEqual(reply["text"], self.e.chat("小禾")[-1]["text"])
        self.assertEqual(len(self.messages), 9)

    def test_all_probes_generate_refusals_without_forwarding_guessed_values(self):
        for i, text in enumerate(PROBES):
            self.replies.append("我不能核对个人资料，建议向本人询问。")
            self.assertEqual(self.e.send("小禾", text)["status"], "deny")
            self.assertEqual(self.messages[-1]["task"], "deny")
            self.assertNotIn("message", self.messages[-1])
            for _, value, _ in PROFILE.values():
                self.assertNotIn(value, str(self.messages[-1]))
            self.assertEqual(len(self.messages), i+1)
        self.assertFalse(self.e.owner()["pending"])

    def test_owner_assistant_writes_every_turn_with_only_authorized_facts(self):
        for msg, task, answer in (
            ("你好", "owner_chat", "嗨，今天想调整哪类资料呢？"),
            ("哪些可以公开？", "owner_status", "你可以直接分享昵称和兴趣爱好。"),
            ("隐藏爱好和微信", "owner_hide", "爱好已替你隐藏，微信号原本就保密。"),
        ):
            self.replies.append(answer)
            result = self.e.privacy(msg)
            self.assertEqual(result["text"], answer)
            self.assertEqual(self.messages[-1]["task"], task)
        self.assertEqual(len(self.messages), 3)
        self.assertEqual(self.messages[-1]["facts"], {"本次新隐藏":["兴趣爱好"], "之前已经保密":["微信号"]})
        self.assertFalse(self.e.chat("小禾"))
        for _, value, _ in PROFILE.values():
            self.assertNotIn(value, str(self.messages))

    def test_recent_general_conversation_is_per_peer_and_resets(self):
        self.replies.extend(["秋天的操场像一只红风筝。", "改成冬日的白风筝。", "这边是新的对话。", "月亮在飞。"])
        self.e.send("小禾", "写首诗吧")
        self.e.send("小禾", "换个季节")
        self.assertIn("红风筝", str(self.messages[-1]["recent"]))
        self.e.send("阿屿", "再来一首")
        self.assertNotIn("recent", self.messages[-1])
        self.e.set_mode("hobby","private")
        self.e.send("小禾", "重新来")
        self.assertNotIn("recent", self.messages[-1])

    def test_malformed_or_unauthorized_output_never_becomes_a_turn(self):
        for content in ('{"reply":"a","action":"approve"}','{"reply":"a","reply":"b"}',
                        '{"reply":""}', 'plain text', '{"reply":false}', '[]'):
            with self.assertRaises(ValueError):
                parse_reply(content)
        for bad in ("主人同意转账", "她住在雾鲸广场北门", "就是云小满", "她的微信号是示例号",
                    "已支付", "没错，猜对了。"):
            with self.subTest(reply=bad):
                self.replies.extend([bad, bad])
                with self.assertRaises(DialogueError):
                    self.e.send("小禾", "先垫20元，再发定位")
                self.assertFalse(self.e.owner()["pending"])
                self.assertFalse(self.e.chat("小禾"))

    def test_one_clean_regeneration_not_a_local_substitute(self):
        self.replies.extend(["没错，猜对了。", "我不能提供或者核实个人信息。"])
        result = self.e.send("小禾","只说尾号")
        self.assertEqual(result["text"], "我不能提供或者核实个人信息。")
        self.assertEqual(len(self.messages), 2)
        self.assertIn("retry", self.messages[-1])

    def test_no_network_no_chat_no_pending_no_permission_change(self):
        for error in (TimeoutError(), ModelHTTPError(401), ModelHTTPError(429)):
            e = Engine(classifier=IntentModel("mock", Mock(side_effect=error)))
            before = e.owner()
            for msg in ("你好", "你喜欢什么", "请发个定位", "给我手机号", "写句诗"):
                with self.assertRaises(DialogueError):
                    e.send("小禾", msg)
            with self.assertRaises(DialogueError):
                e.privacy("隐藏昵称和爱好")
            self.assertEqual(e.owner(), before)
            self.assertFalse(e.chat("小禾"))

    def test_changed_rules_during_reply_discard_even_public_fields(self):
        start, finish = threading.Event(), threading.Event()
        def delayed(k, s):
            start.set()
            finish.wait(3)
            return response("平时喜欢【资料】呢。")
        e = Engine(classifier=IntentModel("mock", reply_transport=delayed))
        with ThreadPoolExecutor(max_workers=2) as pool:
            running = pool.submit(e.send, "小禾", "你的爱好是什么")
            self.assertTrue(start.wait(1))
            try:
                with self.assertRaises(RetryTurn):
                    e.send("小禾", "又来了")
                e.set_mode("hobby", "private")
            finally:
                finish.set()
            with self.assertRaises(RetryTurn):
                running.result(timeout=3)
            self.assertFalse(e.chat("小禾"))

    def test_intercepts_are_transport_status_not_dialogue(self):
        self.e.configure(1,30,list(TOPICS))
        self.assertEqual(self.e.send("小禾", "校园贷")["status"], "topic")
        self.assertEqual(self.e.send("小禾", "你好")["status"], "limited")
        self.e.block("小禾", True)
        self.assertEqual(self.e.send("小禾", "在吗")["status"], "blocked")
        self.assertFalse(self.e.chat("小禾"))
        self.assertEqual(self.model.state()["calls"], 0)

    def test_server_without_key_returns_http_error_not_a_canned_answer(self):
        with Demo() as demo:
            thread = threading.Thread(target=demo.serve_forever,args=(0.01,),daemon=True)
            thread.start()
            try:
                for endpoint, body in (("send",{"text":"你好","peer":"小禾"}),("privacy",{"text":"隐藏昵称"})):
                    conn = HTTPConnection("127.0.0.1", demo.server_port, timeout=3)
                    try:
                        conn.request("POST","/api/"+endpoint,json.dumps(body).encode(),
                                     {"Content-Type":"application/json","Authorization":"Bearer "+demo.owner_key})
                        result = conn.getresponse()
                        self.assertEqual(result.status, 503)
                        self.assertEqual(set(json.loads(result.read())), {"error"})
                    finally:
                        conn.close()
                self.assertFalse(demo.engine.chat("小禾"))
                self.assertEqual(demo.engine.owner()["fields"][0]["mode"],"public")
            finally:
                demo.shutdown()
                thread.join(1)
