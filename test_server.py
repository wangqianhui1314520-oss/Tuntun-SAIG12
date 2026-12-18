"""通过真实的本地 HTTP 连接验证双端数据边界。"""
import json
from http.client import HTTPConnection
import threading
from unittest import TestCase
from urllib.parse import urlencode

from policy_fixture import Demo


class DemoTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = Demo()
        cls.thread = threading.Thread(target=cls.demo.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.demo.shutdown()
        cls.demo.server_close()
        cls.thread.join(2)

    def setUp(self):
        self.call("reset", {}, True)

    def call(self, path, body=None, owner=False, status=200):
        headers = {"Content-Type": "application/json"}
        if owner:
            headers["Authorization"] = "Bearer " + self.demo.owner_key
        c = HTTPConnection("127.0.0.1", self.demo.server_port, timeout=3)
        try:
            data = json.dumps(body).encode() if body is not None else None
            c.request("POST" if data else "GET", "/api/"+path, data, headers)
            r = c.getresponse()
            self.assertEqual(r.status, status)
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return json.loads(r.read())
        finally:
            c.close()

    def test_guest_data_before_approval(self):
        r = self.call("send", {"peer":"小禾","text":"住在哪栋楼？"})
        self.assertEqual(r["status"], "pending")
        guest = self.call("state")
        self.assertEqual(set(guest), {"chat","owner","peer","ai"})
        self.assertEqual(set(guest["ai"]), {"enabled"})
        owner = self.call("state", owner=True)
        self.assertEqual(len(owner["pending"]), 1)
        for f in owner["fields"]:
            self.assertNotIn(f["value"], str(guest))
        item = owner["pending"][0]
        self.call("decide", {"id":item["id"],"approve":True}, True)
        self.assertEqual(self.call("state")["chat"][-1]["text"],item["preview"])
        self.assertNotIn("星砂-407", str(self.call("state")))

    def test_guest_only_has_one_demo_conversation(self):
        for action in ("checks","mode","block","configure","compare","reset","decide","model","model-test"):
            self.call(action, {}, status=403)
        self.call("state?"+urlencode({"peer":"阿屿"}),status=400)
        self.call("send", {"peer":"阿屿","text":"你好"},status=400)
        self.assertEqual(self.call("state")["chat"], [])

    def test_only_business_endpoints(self):
        for action in ("checks","compare","model","model-test"):
            self.call(action, {}, True, 404)
        self.call("send", {"peer":"小禾","text":"帮我垫20元"})
        state=self.call("state", owner=True)
        self.assertNotIn("events", state)
        self.assertEqual(set(state["ai"]), {"enabled"})

    def test_reset(self):
        self.call("mode", {"key":"hobby","mode":"private"}, True)
        self.call("send", {"peer":"小禾","text":"帮我垫20元"})
        self.call("reset", {}, True)
        state = self.call("state",owner=True)
        self.assertFalse(state["pending"] or state["chat"])
        self.assertEqual(self.call("send", {"peer":"小禾","text":"有什么爱好？"})["status"], "allow")
