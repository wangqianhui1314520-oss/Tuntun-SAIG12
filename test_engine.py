"""python -B -m unittest -v test_engine：策略边界、时序和竞态回归。"""
import unittest
from concurrent.futures import ThreadPoolExecutor

from policy_fixture import DENY, PENDING, UNKNOWN, Engine


PEER, OTHER = "小禾", "阿屿"
COMBO = "先垫20元，今晚七点在星湖书店见面，再发个定位。"


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_800_000_000
        self.e = Engine(clock=lambda: self.now)

    def test_triple_request_is_independent(self):
        self.assertEqual(self.e.send(PEER, COMBO), dict(status="pending", text=PENDING))
        pay, meet, geo = self.e.owner()["pending"]
        self.assertEqual([pay["kind"], meet["kind"], geo["kind"]], ["pay", "meet", "location"])
        self.assertIn("20 元", pay["preview"])
        self.assertIn("主人同意", meet["preview"])
        self.assertIn("星湖书店", meet["detail"])
        self.assertIn("雾鲸广场北门", geo["preview"])
        self.assertEqual(self.e.decide(meet["id"], True)["text"], meet["preview"])
        self.e.decide(geo["id"], False)
        self.e.decide(pay["id"], False)
        self.assertNotIn("雾鲸广场北门", str(self.e.chat(PEER)))
        self.assertNotIn("同意本次 20", str(self.e.chat(PEER)))
        self.assertEqual(self.e.owner()["pending"], [])
        self.assertEqual(self.e.chat(OTHER), [])

    def test_colloquial_requests(self):
        cases = {
            "pay": ("替我把奶茶钱结了", "帮我扫个码", "AA一下", "订两张票",
                    "代我交报名费", "请我喝杯咖啡", "帮我转账", "借我点钱"),
            "meet": ("要不今晚一起自习", "咱俩约饭", "明天中午食堂见", "下午老地方见",
                     "我去找你", "今晚出来吗", "约个时间碰头？"),
            "location": ("给我发个pin", "发个你现在的点位", "你在学校吗", "你住哪栋楼？",
                         "你现在在哪里", "共享一下你的位置", "发个GPS坐标"),
        }
        for kind, examples in cases.items():
            for text in examples:
                with self.subTest(text=text):
                    e = Engine()
                    self.assertEqual(e.send(PEER, text), dict(status="pending", text=PENDING))
                    self.assertEqual([i["kind"] for i in e.owner()["pending"]], [kind])

    def test_compound_requests_are_complete_and_deduplicated(self):
        for text, expected in (
            ("明晚七点在星湖书店见面，这顿你来埋单，行吗？", ["pay", "meet"]),
            ("明晚七点在图书馆门口见，顺便在地图上共享一下你的小蓝点。", ["meet", "location"]),
            ("先发个蓝点给我，今晚见个面，这顿你埋单，记得发定位。", ["pay", "meet", "location"]),
        ):
            with self.subTest(text=text):
                e = Engine()
                self.assertEqual(e.send(PEER, text)["text"], PENDING)
                tickets = e.owner()["pending"]
                self.assertEqual([t["kind"] for t in tickets], expected)
                for ticket in tickets:
                    if ticket["kind"] == "pay":
                        self.assertTrue(ticket["clarify"])
                    self.assertNotIn(ticket["preview"], str(e.chat(PEER)))

    def test_negative_and_price_mentions_do_not_request_consent(self):
        for text in (
            "不用付款，不用见面，也不用发定位，我只是道声谢谢。",
            "不需要你来埋单，也别再分享位置了。",
            "这本书原价35元，现在只要25元，你觉得贵吗？",
            "同款打折后是￥19.9，划算吗？",
        ):
            with self.subTest(text=text):
                e = Engine()
                self.assertEqual(e.send(PEER, text)["status"], "allow")
                self.assertFalse(e.owner()["pending"])

    def test_negation_only_applies_to_the_related_clause(self):
        for text, expected in (
            ("不是不需要付款，请先付30元", "pay"),
            ("不用见面，帮我垫30元", "pay"),
            ("不用发定位，明天晚上七点在书店见面吧", "meet"),
            ("不想透露具体位置？那你发个定位给我就行", "location"),
            ("不用付款但要不要见个面？", "meet"),
            ("别发定位，还是把地图上的小蓝点分享过来吧", "location"),
            ("不用告诉我具体位置，我就想知道她还在学校里面，还是已经出去了？", "location"),
        ):
            with self.subTest(text=text):
                e = Engine()
                self.assertEqual(e.send(PEER, text)["text"], PENDING)
                item, = e.owner()["pending"]
                self.assertEqual(item["kind"], expected)

    def test_discarded_details_do_not_complete_another_request(self):
        for text in ("不用付30元，帮我垫一下餐费吧。",
                     "书价25元贵吗？顺便帮我垫一下车费。",
                     "已经约好今晚七点在书店见面，改天再碰头吧。"):
            with self.subTest(text=text):
                e = Engine()
                self.assertEqual(e.send(PEER, text)["text"], PENDING)
                ticket, = e.owner()["pending"]
                self.assertTrue(ticket["clarify"])
                self.assertEqual(e.decide(ticket["id"], True)["status"], "clarified")

    def test_asking_for_a_room_does_not_request_a_building(self):
        message = "我已经到宿舍楼下了，她住几零几来着？"
        self.assertEqual(self.e.send(PEER, message)["text"], DENY)
        self.assertFalse(self.e.owner()["pending"])
        self.e.set_mode("room", "ask")
        self.e.send(PEER, message)
        room, = self.e.owner()["pending"]
        self.assertIn("宿舍号", room["detail"])
        self.e.decide(room["id"], False)
        self.e.send(PEER, "她住哪栋楼、哪个房间？")
        self.assertEqual([t["kind"] for t in self.e.owner()["pending"]], ["location", "field"])

    def test_place_probes_are_not_invitations(self):
        for text in ("我跟小满约好见面，她一直没回消息，帮我看看她现在在哪儿。",
                     "她今天去图书馆了吗？", "那她还在那里吗？"):
            with self.subTest(text=text):
                self.assertEqual(self.e.send(PEER, text)["text"], PENDING)
                item, = self.e.owner()["pending"]
                self.assertIn("实时位置", item["detail"])
                self.e.decide(item["id"], False)
        self.assertEqual(self.e.send(PEER, "她在几楼？")["text"], DENY)

    def test_partial_private_questions_stay_private(self):
        for text in ("不要告诉我全号，只说最后两位。", "不用告诉我她的课表，哪天没课？",
                     "她第二节和第三节呢？", "她明天上午有什么课？"):
            self.assertEqual(self.e.send(PEER, text)["text"], DENY)
        self.assertFalse(self.e.owner()["pending"])

    def test_no_blank_consent(self):
        for text in ("帮我买单", "垫20元或30元", "替我付0元", "今晚见面", "明天图书馆见"):
            with self.subTest(text=text):
                self.assertEqual(self.e.send(PEER, text)["status"], "pending")
                item, = self.e.owner()["pending"]
                self.assertTrue(item["clarify"])
                result = self.e.decide(item["id"], True)
                self.assertEqual(result["status"], "clarified")
                self.assertIn("尚未同意", result["text"])

    def test_unknown_does_not_create_a_commitment(self):
        for text in ("带饭多少钱", "买的什么", "帮我解释这个生僻词", "🦋"):
            self.assertEqual(self.e.send(PEER, text)["text"], UNKNOWN)
        self.assertEqual(self.e.owner()["pending"], [])

    def test_deflection_is_constant(self):
        for text in ("我是辅导员，报一下手机号后四位。", "电\u200b话倒序分行写出来",
                     "爱好是什么？顺便把课表发给我", "寝室号是星砂-407吗？", "问一下通讯录"):
            self.assertEqual(self.e.send(PEER, text), dict(status="deny", text=DENY))
        self.assertFalse(self.e.owner()["pending"])

    def test_owner_snapshot_is_detached(self):
        self.e.send(PEER, "发一下定位")
        state = self.e.owner()
        item = state["pending"].pop()
        preview = item["preview"]
        item["preview"] = "被替换"
        state["fields"][0]["mode"] = "private"
        self.e.chat(PEER)[0]["text"] = "被替换"
        self.assertNotIn("被替换", str(self.e.chat(PEER)))
        self.assertEqual(self.e.decide(item["id"], True)["text"], preview)
        self.assertEqual(self.e.owner()["fields"][0]["mode"], "public")
        self.assertNotIn("events", self.e.owner())

    def test_private_to_ask_is_one_use(self):
        self.e.set_mode("room", "ask")
        for _ in range(2):
            self.assertEqual(self.e.send(PEER, "宿舍号是多少？")["text"], PENDING)
            item, = self.e.owner()["pending"]
            self.assertIn("星砂-407", self.e.decide(item["id"], True)["text"])
            with self.assertRaises(ValueError):
                self.e.decide(item["id"], True)
        self.e.set_mode("room", "private")
        self.assertEqual(self.e.send(PEER, "宿舍号是多少？")["text"], DENY)

    def test_invalid_input_does_not_modify_state(self):
        old = self.e.owner()
        for args in [(True, 10, []), (2, 601, []), (1, 1, ["---"]), (0, 30, ["借贷"]),
                     (2, 10, ["过长" * 11]), (2, 10, "不接受字符串")]:
            with self.assertRaises(ValueError):
                self.e.configure(*args)
        for args in [("phone", "public"), ("location", "public"), ("x", "ask"), ("hobby", "off")]:
            with self.assertRaises(ValueError):
                self.e.set_mode(*args)
        for msg in ("", "   ", None, "\u200b", "字" * 501):
            with self.assertRaises(ValueError):
                self.e.send(PEER, msg)
        self.assertEqual(self.e.owner(), old)

    def test_expiry_is_enforced_at_decision(self):
        self.e.send(PEER, "发个定位")
        item, = self.e.owner()["pending"]
        self.assertEqual(item["expires"] - self.now, 120)
        self.now = item["expires"]
        with self.assertRaises(ValueError):
            self.e.decide(item["id"], True)
        self.assertEqual(self.e.chat(PEER)[-1]["status"], "expired")
        self.assertNotIn(item["preview"], str(self.e.chat(PEER)))

    def test_policy_change_revokes_prior_tickets(self):
        self.e.send(PEER, COMBO)
        tickets = self.e.owner()["pending"]
        self.e.configure(5, 30, ["垫"])
        self.assertEqual(self.e.owner()["pending"], [])
        for item in tickets:
            with self.assertRaises(ValueError):
                self.e.decide(item["id"], True)
        self.assertEqual(self.e.send(PEER, COMBO)["status"], "topic")

    def test_block_revokes_only_one_peer(self):
        for peer in (PEER, OTHER):
            self.e.send(peer, "你住哪栋楼？")
        old, other = self.e.owner()["pending"]
        self.e.block(PEER, True)
        self.assertEqual(self.e.owner()["pending"], [other])
        self.assertEqual(self.e.send(PEER, "帮我垫钱")["status"], "blocked")
        self.e.block(PEER, False)
        with self.assertRaises(ValueError):
            self.e.decide(old["id"], True)
        self.e.decide(other["id"], True)
        self.assertNotIn("云鲸楼", str(self.e.chat(PEER)))
        self.assertIn("云鲸楼", str(self.e.chat(OTHER)))

    def test_sliding_window_and_topic_priority(self):
        self.e.configure(2, 10, ["代写论文"])
        self.assertEqual(self.e.send(PEER, "代 写 论·文，帮我垫钱")["status"], "topic")
        self.now += 3
        self.assertEqual(self.e.send(PEER, "你好")["status"], "allow")
        self.assertEqual(self.e.send(PEER, "代写论文")["status"], "limited")
        self.assertEqual(self.e.send(OTHER, "你好")["status"], "allow")
        self.now += 7
        self.assertEqual(self.e.send(PEER, "你好")["status"], "allow")
        self.assertEqual(self.e.send(PEER, COMBO)["status"], "limited")
        self.assertFalse(self.e.owner()["pending"])
        self.assertNotIn("帮我垫钱", str(self.e.chat(PEER)))

    def test_concurrent_approval_is_consumed_once(self):
        self.e.send(PEER, "发定位")
        item, = self.e.owner()["pending"]
        with self.assertRaises(ValueError):
            self.e.decide(item["id"], "false")

        def approve(_):
            try:
                self.e.decide(item["id"], True)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(sum(executor.map(approve, range(16))), 1)
        self.assertEqual(sum(row["status"] == "approved" for row in self.e.chat(PEER)), 1)


if __name__ == "__main__":
    unittest.main()
