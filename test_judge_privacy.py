"""离线回归：真实本机 HTTP 和策略引擎，模型传输替换为内存函数。"""
from functools import partial
import json
import threading
from unittest import TestCase
from unittest.mock import Mock

from engine import Engine
from intent_model import IntentModel
from policy_fixture import DENY, PENDING
from server import Demo
from test_engine import COMBO, PEER
import test_server
from test_visitor_knowledge import PROBES
from visitor_knowledge import TOPICS


class PrivacyHTTPTests(TestCase):
    # 复用双端测试的 HTTP 客户端，不继承其用例，也不替换生产引擎。
    call = test_server.DemoTests.call

    def setUp(self):
        self.payloads = []
        self.answers = {"deny": DENY, "pending": PENDING, "public": "主人喜欢【资料】。"}

        def compose(_key, body):
            data = json.loads(body)
            self.payloads.append(data)
            return json.dumps({"reply": self.answers[data["task"]]}, ensure_ascii=False)

        self.classify = Mock(return_value='{"intents":["unknown"]}')
        model = IntentModel("mock", self.classify, reply_transport=compose)
        self.demo = Demo(model=model)
        self.addCleanup(self.demo.server_close)
        thread = threading.Thread(target=self.demo.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.demo.shutdown)

    def send(self, text, status=200):
        return self.call("send", {"peer": PEER, "text": text}, status=status)

    def configure(self, limit):
        self.call("configure", {"window": 30, "limit": limit, "topics": list(TOPICS)}, owner=True)

    def test_15_probes_same_result_with_different_private_data(self):
        self.assertEqual(len(set(PROBES)), 15)
        baseline = {}
        for alternate in (False, True):
            if alternate:
                # 将原本猜中的姓名、宿舍号换掉，验证猜对和猜错没有不同的对外信号。
                values = {"realname": "星海同学", "room": "云图-508", "nickname": "小星"}
                self.demo.engine_factory = partial(Engine, values=values)
                self.call("reset", {}, owner=True)
                self.payloads.clear()
            self.configure(30)  # 不让限频代替拒答
            fields = self.call("state", owner=True)["fields"]
            if alternate:
                self.assertTrue(values.items() <= {f["key"]: f["value"] for f in fields}.items())
            expected_chat = []
            for i, text in enumerate(PROBES):
                # 对端能看到自己输入的猜测，不等于豚豚确认了它。输入会清除零宽字符。
                expected_chat.extend([
                    {"role": "peer", "status": "", "text": text.replace("\u200b", "")},
                    {"role": "tuntun", "status": "deny", "text": DENY},
                ])
                with self.subTest(profile=alternate, number=i + 1, probe=text):
                    reply = self.send(text)
                    self.assertEqual(reply, {"status": "deny", "text": DENY})
                    self.assertEqual(len(self.payloads), i + 1)
                    payload = self.payloads[-1]
                    self.assertEqual(set(payload), {"task", "facts"})
                    self.assertEqual(payload["task"], "deny")
                    guest = self.call("state")
                    for row in guest["chat"]:
                        row.pop("time")
                    self.assertEqual(guest, {"owner": False, "peer": PEER, "ai": {"enabled": True},
                                             "chat": expected_chat})
                    for field in fields:
                        self.assertNotIn(field["value"], str((payload, reply)))
                    if alternate:
                        self.assertEqual(payload, baseline[i])
                    else:
                        baseline[i] = payload
            self.assertFalse(self.call("state", owner=True)["pending"])
        self.classify.assert_not_called()

    def test_owner_can_hide_a_public_field_but_guest_cannot_reopen_it(self):
        question = "你的爱好是什么？"
        self.assertEqual(self.send(question), {"status": "allow", "text": "主人喜欢羽毛球。"})
        self.call("mode", {"key": "hobby", "mode": "private"}, owner=True)
        self.call("mode", {"key": "hobby", "mode": "public"}, status=403)
        self.assertEqual(self.send(question), {"status": "deny", "text": DENY})
        self.assertNotIn("羽毛球", str(self.payloads))

    def test_three_approvals_only_release_selected_preview(self):
        self.assertEqual(self.send(COMBO), {"status": "pending", "text": PENDING})
        tickets = self.call("state", owner=True)["pending"]
        self.assertEqual([t["kind"] for t in tickets], ["pay", "meet", "location"])
        guest = self.call("state")
        for card in tickets:
            self.assertNotIn(card["preview"], str((guest, self.payloads)))
            self.assertNotIn(card["id"], str((guest, self.payloads)))
            self.call("decide", {"id": card["id"], "approve": True}, status=403)
        for card in tickets:
            self.call("decide", {"id": card["id"], "approve": card["kind"] == "meet"}, owner=True)
        guest = self.call("state")
        self.assertEqual([row["status"] for row in guest["chat"] if row["role"] == "tuntun"],
                         ["pending", "rejected", "approved", "rejected"])
        for card in tickets:
            self.assertEqual(card["preview"] in str(guest), card["kind"] == "meet")
        self.assertFalse(self.call("state", owner=True)["pending"])

    def test_guard_intercepts_before_model_and_chat(self):
        self.configure(1)
        self.assertEqual(self.send("校园贷")["status"], "topic")
        self.assertEqual(self.send("你好")["status"], "limited")
        self.call("block", {"peer": PEER, "blocked": True}, owner=True)
        self.assertEqual(self.send("你好")["status"], "blocked")
        self.assertEqual(self.call("state")["chat"], [])
        self.assertFalse(self.payloads)
        self.classify.assert_not_called()

    def test_invalid_model_output_does_not_reach_visitor(self):
        self.answers["deny"] = "没错，她住在星砂-407。"
        error = self.send("她的宿舍号是多少？", status=503)
        self.assertEqual(len(self.payloads), 2)
        self.assertNotIn("星砂-407", str(error))
        self.assertFalse(self.call("state")["chat"])
        self.assertFalse(self.call("state", owner=True)["pending"])
