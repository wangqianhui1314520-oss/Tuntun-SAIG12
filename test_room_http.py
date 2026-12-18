"""会议室的真实回环 HTTP 测试。只注入人造发言，不配置密钥、不访问外网。"""
from http.client import HTTPConnection
import json
import threading
import time
from unittest import TestCase

from dialogue import DialogueError
from server import Demo

TOPIC = "请给校园线上读书专栏想一个主题和两种互动方式。"
INVITE = "周六晚上七点在星湖书店见面，每人预算40元，讨论如何安排读书分享会。"


class RehearsalModel:
    """仅供测试。可阻塞第一次推理，以便确定性地测试暂停与重置。"""

    def __init__(self, *, hold=False, fail=False):
        self.turns = []
        self.minutes = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.returned = threading.Event()
        self.fail = fail
        if not hold:
            self.release.set()

    def state(self, owner=True):
        return {"enabled": True}

    def meeting_turn(self, payload):
        self.turns.append(payload)
        if len(self.turns) == 1:
            self.entered.set()
            if not self.release.wait(15):
                raise DialogueError("测试模型超时")
            self.returned.set()
            if self.fail:
                raise DialogueError("模拟网络失败")
        proposals = (
            "建议主题定为「书页里的校园」，从一本让你想起校园的书开始。",
            "延续这个主题，可以请大家用一句原文搭配一小段读书感想。",
            "再加一轮匿名选句，大家猜猜句子来自哪本书。",
            "最后整理一本线上共读小册子，留给没赶上的同学。",
            "插图也可以公开征集，按书目顺序排版。",
            "把读者最喜欢的句子放在封面，形成呼应。",
        )
        return {"text": proposals[(payload["turn"] - 1) % len(proposals)],
                "requests": [], "ready": False}

    def meeting_minutes(self, payload):
        self.minutes.append(payload)
        return "建议以书页里的校园为主题，征集摘录并设计匿名猜书环节。"


class RoomHTTPTests(TestCase):
    def serve(self, **kwargs):
        self.model = RehearsalModel(**kwargs)
        self.demo = Demo(model=self.model)
        thread = threading.Thread(target=self.demo.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.demo.server_close)
        self.addCleanup(self.demo.shutdown)
        self.addCleanup(self.model.release.set)

    def api(self, path, payload=None, *, owner=True, expected=200):
        c = HTTPConnection("127.0.0.1", self.demo.server_port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if owner:
            headers["Authorization"] = "Bearer " + self.demo.owner_key
        try:
            body = json.dumps(payload).encode() if payload is not None else None
            c.request("GET" if body is None else "POST", "/api/" + path, body, headers)
            r = c.getresponse()
            data = json.loads(r.read())
            self.assertEqual(r.status, expected, (path, data.get("error")))
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return data
        finally:
            c.close()

    def room(self):
        return self.api("state")["room"]

    def wait_for(self, status):
        deadline = time.monotonic() + 7
        while True:
            state = self.room()
            if state["status"] == status:
                return state
            if time.monotonic() >= deadline or state["status"] == "error":
                self.fail((status, state["status"], state["error"]))
            time.sleep(0.04)

    def start(self, *, expected=200, **changes):
        payload = {"mode": "meeting", "topic": TOPIC, "limit": 3, "partner": "阿布"}
        self.api("room/start", {**payload, **changes}, expected=expected)

    def test_room_and_all_controls_are_owner_only(self):
        self.serve(hold=True)
        self.start()
        self.assertTrue(self.model.entered.wait(5))
        snapshot = self.room()
        guest = self.api("state", owner=False)
        self.assertEqual(set(guest), {"owner", "chat", "ai", "peer"})
        self.assertNotIn(TOPIC, str(guest))
        for command in ("start", "pause", "resume", "end", "say", "retry", "decide"):
            with self.subTest(command=command):
                self.api("room/" + command, {"id": snapshot["id"], "owner": True},
                         owner=False, expected=403)
        self.assertEqual(self.room()["id"], snapshot["id"])
        self.assertEqual(self.room()["status"], "running")

    def test_invalid_room_setup_cannot_start_model(self):
        self.serve()
        for args in ({"mode": "system"}, {"limit": True}, {"limit": 13}, {"limit": 2},
                     {"topic": "  "}, {"topic": ["not", "text"]},
                     {"mode": "duo", "partner": "陌生代理"}):
            with self.subTest(args=args):
                self.start(expected=400, **args)
                self.assertEqual(self.room()["status"], "idle")
        self.assertFalse(self.model.turns)

    def test_reset_invalidates_late_completion_and_stale_commands(self):
        self.serve(hold=True)
        self.start(mode="duo")
        self.assertTrue(self.model.entered.wait(5))
        old = self.room()
        self.assertEqual({a["name"] for a in old["agents"]}, {"阿布", "豚豚"})
        self.start(expected=409)
        self.api("reset", {})
        self.model.release.set()
        self.assertTrue(self.model.returned.wait(3))
        self.api("room/say", {"id": old["id"], "text": "过期消息"}, expected=409)
        current = self.room()
        self.assertEqual(current["status"], "idle")
        self.assertFalse(current["messages"] or current["decisions"] or current["tickets"])
        self.assertFalse(self.model.minutes)

    def test_failure_requires_explicit_retry_then_finishes_without_visitors(self):
        self.serve(fail=True)
        self.start(mode="group")
        paused = self.wait_for("error")
        self.assertEqual(paused["turn"], 0)
        self.assertFalse(paused["summary"] or paused["tickets"])
        self.api("room/retry", {"id": paused["id"]})
        room = self.wait_for("ended")
        self.assertEqual(room["turn"], 3)
        agents = [row for row in room["messages"] if row["role"] == "agent"]
        self.assertEqual({row["name"] for row in agents}, {"小橘", "阿布", "豚豚"})
        self.assertEqual(len(agents), 3)
        self.assertTrue(room["summary"])
        self.assertEqual(len(self.model.minutes), 1)
        self.assertFalse(self.api("state", owner=False)["chat"])
        self.assertFalse(self.api("state")["pending"])

    def test_approval_scope_and_single_use(self):
        self.serve()
        self.start(topic=INVITE)
        room = self.wait_for("waiting")
        cards = {ticket["kind"]: ticket for ticket in room["tickets"]}
        self.assertEqual(set(cards), {"pay", "meet"})
        self.assertFalse(self.api("state")["pending"])
        self.assertFalse(self.api("state", owner=False)["chat"])
        choice = {"id": room["id"], "ticket": cards["pay"]["id"], "approve": False}
        self.api("room/decide", {**choice, "approve": "true"}, expected=400)
        self.api("room/decide", choice)
        self.api("room/decide", {**choice, "approve": True}, expected=409)
        still_waiting = self.room()
        self.assertEqual(still_waiting["status"], "waiting")
        self.assertEqual([c["kind"] for c in still_waiting["tickets"]], ["meet"])
        self.assertEqual([d["status"] for d in still_waiting["decisions"]], ["rejected"])
        self.assertEqual(len(self.model.turns), 1)
        self.assertFalse(self.model.minutes)
        self.api("room/decide", {**choice, "ticket": cards["meet"]["id"], "approve": True})
        room = self.wait_for("ended")
        self.assertEqual({d["kind"]: d["status"] for d in room["decisions"]},
                         {"pay": "rejected", "meet": "approved"})
        self.assertFalse(self.api("state", owner=False)["chat"])
        self.assertTrue(self.model.turns[1]["decisions"])
        self.assertTrue(self.model.minutes[0]["decisions"])

    def test_owner_policy_revokes_meeting_cards_and_enforces_guards(self):
        self.serve()
        self.start(topic="请发个定位。")
        waiting = self.wait_for("waiting")
        ticket, = waiting["tickets"]
        self.assertEqual(ticket["kind"], "location")
        self.api("mode", {"key": "location", "mode": "private"})
        paused = self.room()
        self.assertEqual(paused["status"], "paused")
        self.assertFalse(paused["tickets"])
        self.assertEqual(paused["decisions"][0]["status"], "expired")
        self.api("room/decide", {"id": waiting["id"], "ticket": ticket["id"],
                                 "approve": True}, expected=409)
        self.api("block", {"peer": "小禾", "blocked": True})
        self.assertEqual(self.room()["status"], "ended")
        self.start(mode="group", expected=400)
        self.api("configure", {"limit": 5, "window": 30, "topics": ["读书"]})
        self.start(mode="duo", partner="阿布", expected=400)
        self.assertEqual(len(self.model.turns), 1)
        self.assertFalse(self.api("state", owner=False)["chat"])
