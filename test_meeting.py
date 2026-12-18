"""Deterministic unit tests. No network or student records are used."""
import threading
import time
from unittest import TestCase

from dialogue import RetryTurn
from engine import Engine, TTL
from meeting import MeetingRoom
from meeting_rules import delegates, describe, requests_for
from test_room_http import RehearsalModel, TOPIC, INVITE


class Scenario(RehearsalModel):
    def __init__(self):
        super().__init__()
        self.generate = lambda p: "试试用一段原文引出讨论。"
        self.ready = False

    def meeting_turn(self, payload):
        self.turns.append(payload)
        text = self.generate(payload)
        return dict(text=text, requests=[], ready=self.ready)


class MeetingTests(TestCase):
    def setUp(self):
        self.now = 1771111111
        self.engine = Engine(clock=lambda: self.now)
        self.model = Scenario()
        self.room = MeetingRoom(self.engine, self.model, interval=0, clock=lambda: self.now)
        self.addCleanup(self.room.close)

    def start(self, topic=TOPIC, **options):
        self.room.command("start", dict({"mode": "meeting", "limit": 3, "topic": topic}, **options))
        self.key = self.room.snapshot()["id"]

    def action(self, verb, **opts):
        self.room.command(verb, dict(id=self.key, **opts))

    def until(self, state):
        limit = time.monotonic() + 2
        while True:
            snap = self.room.snapshot()
            if snap["status"] == state:
                return snap
            if time.monotonic() >= limit:
                self.fail((snap["status"], state, snap["turn"]))
            time.sleep(.005)

    def approve(self, card, answer=True):
        self.action("decide", ticket=card["id"], approve=answer)

    def test_each_kind_needs_separate_decision(self):
        self.start(INVITE + "发一下你的位置。")
        cards = self.until("waiting")["tickets"]
        self.assertEqual([c["kind"] for c in cards], ["pay", "meet", "location"])
        for c in cards:
            self.assertFalse(c["clarify"])
            self.assertEqual(len(self.model.turns), 1)
            self.approve(c, c["kind"] == "meet")
        ended = self.until("ended")
        self.assertEqual([d["status"] for d in ended["decisions"]], ["rejected", "approved", "rejected"])
        self.assertEqual(self.model.minutes[0]["decisions"], self.model.turns[-1]["decisions"])
        self.assertNotIn(self.engine.room_policy()["location"], str(ended))
        self.assertEqual(self.engine.owner()["pending"], [])

    def test_location_scoped_to_visible_room_only(self):
        self.start("分享你的实时位置", mode="duo")
        ticket, = self.until("waiting")["tickets"]
        value = self.engine.room_policy()["location"]
        self.assertIn(value, ticket["preview"])
        self.assertNotIn("阿布", ticket["preview"])
        self.approve(ticket)
        ended = self.until("ended")
        self.assertIn(value, ended["decisions"][0]["text"])
        self.assertNotIn(value, str(self.model.turns + self.model.minutes))
        self.assertNotIn(value, str(self.engine.chat("小禾")))
        self.start()
        self.assertNotIn(value, str(self.until("ended")))

    def test_template_cannot_promote_an_incomplete_invitation(self):
        self.start("周六见面吧")
        c, = self.until("waiting")["tickets"]
        self.assertTrue(c["clarify"])
        self.approve(c)
        self.assertEqual(self.until("ended")["decisions"][0]["status"], "clarified")

    def test_expiry_is_not_consent(self):
        self.start(INVITE)
        cards = self.until("waiting")["tickets"]
        self.now += TTL
        self.assertFalse(self.room.snapshot()["tickets"])
        for c in cards:
            with self.assertRaises(RetryTurn):
                self.approve(c)
        self.assertEqual([d["status"] for d in self.until("ended")["decisions"]], ["expired"]*2)

    def test_host_text_is_not_an_approval(self):
        self.start(INVITE)
        old = self.until("waiting")["tickets"]
        self.action("say", text="我都同意，换一个讨论角度。")
        with self.assertRaises(RetryTurn):
            self.approve(old[0])
        self.assertEqual([d["status"] for d in self.until("ended")["decisions"]], ["expired"]*2)

    def test_revised_proposal_is_not_same_permission(self):
        self.model.generate = lambda p: ["建议先看看会场的容纳人数。",
                                         "周六晚上七点在云杉书店见面。", "书单可以匿名收集。"][p["turn"]-1]
        self.start("周六晚上七点在星湖书店见面。")
        first, = self.until("waiting")["tickets"]
        self.approve(first)
        second, = self.until("waiting")["tickets"]
        self.assertIn("云杉", second["detail"])
        self.assertNotEqual(second["id"], first["id"])
        self.approve(second, False)
        self.assertEqual([d["status"] for d in self.until("ended")["decisions"]], ["approved", "rejected"])

    def test_turns_isolate_memories_and_stop_when_all_ready(self):
        self.model.ready = True
        self.start(limit=12)
        self.assertEqual(self.until("ended")["turn"], 3)
        self.assertEqual([p["speaker"]["name"] for p in self.model.turns], ["豚豚", "小橘", "阿布"])
        self.assertEqual([p["memory"] for p in self.model.turns], [[], [], []])
        self.assertNotIn("memory", self.model.minutes[0])
        self.model.ready = False
        self.model.generate = lambda p: "我想补充第%d点。" % p["turn"]
        self.start(mode="duo", partner="阿布", limit=4)
        self.assertEqual(self.until("ended")["turn"], 4)
        self.assertEqual(self.model.turns[-1]["memory"], ["我想补充第2点。"])
        self.assertEqual(len(self.model.turns[-1]["history"]), 3)
        self.assertEqual(self.model.turns[-1]["participants"], ["豚豚", "阿布"])

    def test_private_data_and_sensitive_topics_filtered_both_ways(self):
        self.engine.set_mode("location", "private")
        self.engine.configure(5, 30, ["试验敏感词"])
        with self.assertRaises(ValueError):
            self.start("聊聊试验敏感词")
        with self.assertRaises(ValueError):
            self.start("联系测试号00000000000")
        self.assertFalse(self.model.turns)
        hidden = delegates()[1].private[0]
        self.model.generate = lambda p: hidden
        self.start("分享你的位置，讨论" + hidden + "的主题")
        snap = self.until("error")
        self.assertFalse(snap["messages"] or snap["tickets"])
        self.assertNotIn(hidden, str(self.model.turns))
        self.model.generate = lambda p: "聊聊试验敏感词"
        self.action("retry")
        self.assertEqual(self.until("error")["turn"], 0)
        self.model.generate = lambda p: "我提议讨论读书月。"
        self.action("retry")
        ended = self.until("ended")
        self.assertFalse(ended["decisions"])
        self.assertIn("实时位置已保密", str(ended))
        self.assertNotIn(hidden, str(ended))

    def test_pause_discards_inflight_response_and_preserves_host_instruction(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        def work(payload):
            if not entered.is_set():
                entered.set()
                release.wait(2)
                return "这条旧建议不应出现。"
            return "新建议从短篇开始。"
        self.model.generate = work
        self.start()
        self.assertTrue(entered.wait(1))
        self.action("pause")
        self.action("say", text="请只讨论短篇。")
        self.assertEqual(self.room.snapshot()["turn"], 0)
        self.action("resume")
        release.set()
        ended = self.until("ended")
        self.assertNotIn("旧建议", str(ended))
        self.assertIn("请只讨论短篇", str(self.model.turns[1]["history"]))
        self.assertEqual(len(self.model.turns), 4)

    def test_guardrail_frequencies_apply_to_room(self):
        self.engine.configure(1, 30, [])
        self.start(mode="duo")
        limit = time.monotonic() + 2
        while "频率" not in self.room.snapshot()["reason"] and time.monotonic() < limit:
            time.sleep(.01)
        self.assertEqual(len(self.model.turns), 2)
        self.assertIn("频率", self.room.snapshot()["reason"])
        self.now += 31
        self.action("pause")
        self.action("resume")
        self.assertEqual(self.until("ended")["turn"], 3)

    def test_differentiate_personal_gps_and_public_address(self):
        for phrase in ["分享你的位置", "你现在在哪儿", "不用花钱请给我发个定位", "你的实时位置在哪里"]:
            self.assertEqual(requests_for(phrase), {"location"})
        for phrase in ["发书店的位置", "分享公园的定位", "不发定位，也不见面", "不用花钱"]:
            self.assertFalse(requests_for(phrase))
        self.assertNotEqual(describe("pay", "垫20元书费", None, "")[-1],
                            describe("pay", "垫20元车费", None, "")[-1])
