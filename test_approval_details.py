"""离线验证：审批只承诺明确的一次；来信不是可执行语句。"""
import unittest

from approval_details import describe_request


class ApprovalDetailsTests(unittest.TestCase):
    def assert_clarified(self, kind, examples):
        for text in examples:
            with self.subTest(text=text):
                summary, reply = describe_request(kind, text)
                self.assertTrue(summary.endswith("待澄清"))
                self.assertIn("尚未同意", reply)

    def test_single_cost(self):
        for text, amount in (
            ("帮我垫20元", "20"), ("替我付 ０．０１ 元", "0.01"),
            ("帮我转 12.50 元到卡上", "12.50"), ("请帮我支付￥20元", "20"),
            ("你先借我两块钱", "2"), ("请转十元", "10"), ("先垫二十块", "20"),
            ("你出三十五元", "35"), ("帮我垫一百元", "100"),
            ("帮我垫羽毛球费20元", "20"), ("你先把20元垫一下", "20"),
        ):
            with self.subTest(text=text):
                summary, reply = describe_request("pay", text)
                self.assertEqual(summary, f"单次支出 {amount} 元")
                self.assertIn(f"仅同意本次 {amount} 元", reply)
                self.assertIn("未实际转账", reply)

    def test_money_never_parses_a_suffix(self):
        self.assert_clarified("pay", (
            "付0元", "先付-10元", "请转−20元", "借我.5元", "请转123456元",
            "垫19.999元", "付1,023元", "先垫1e3元", "先付一百二元",
            "帮我垫一千零一元", "给我三四十块", "请帮我付五元八角",
            "转2 0元", "先付5块5", "付10元和五美元", "转二十元半",
        ))

    def test_multiple_approximate_or_repeating_costs(self):
        self.assert_clarified("pay", (
            "垫10到20元", "替我付10 ~ 50元", "付十五至二十块", "付20-30元",
            "先付20元，另交8", "先垫10元，再转二十元", "转20元，加¥10",
            "先付10元，另付一笔", "垫20元或30元", "每周20元", "每小时20元",
            "先交20元，分两次", "请转20元左右", "帮我付约20元", "最多付20元",
            "我给20元，你帮我垫一下", "你先帮忙垫点钱", "请转20元以上",
            "10 到 20 元", "先付二十元，分成两次", "先垫20元，再来50",
            "这张票20元，帮我垫车费", "先付20元加上5",
        ))

    def test_meeting_has_one_date_time_and_place(self):
        for text in (
            "今晚七点在星湖书店见面", "明天上午七点半在图书馆南门见",
            "明晚19:30在食堂见", "下周三晚上八点零五分在图书馆门口碰头",
            "周三七点在图书馆见", "明天晚上七点在书店见面吧",
            "2028年2月29日19时30分在图书馆见面", "今天下午三点在学校门口碰面",
        ):
            with self.subTest(text=text):
                summary, reply = describe_request("meet", text)
                self.assertEqual(summary, "单次见面")
                self.assertIn("主人同意本条", reply)
                self.assertNotIn("星湖书店", reply)

    def test_invalid_or_ambiguous_meetings(self):
        self.assert_clarified("meet", (
            "明天24点在书店见", "明天129点在书店见", "明天二十五点在书店见",
            "明天7:71在书店见", "明天7:300在书店见", "明天七点六十分在书店见",
            "今天下午25点30分在书店见", "明天早上19点在书店见", "今晚13点书店见面",
            "明天7点或8点在书店见", "明天7点、9点在书店见", "明天七八点在书店见",
            "明天7-8点在书店见", "今晚7点左右在书店见", "今晚7点后书店见",
            "明天后天七点在书店见", "周一到周五晚上七点在书店见", "每晚七点在书店见",
            "2月31日19点在图书馆见", "2027年2月29日14:30在书店见",
            "明天7点书店和图书馆碰头", "今晚七点食堂还是书店见", "今晚7点在我家门口见",
            "今晚七点见", "图书馆七点见", "今天7点在书店附近见", "到3号楼7点在书店见",
            "我今天七点路过图书馆，改天再见面", "今晚七 到 八点在图书馆见",
            "我今天七点上课，图书馆见面吧", "今天7点不到在食堂见",
        ))

    def test_compound_requests_do_not_borrow_ambiguity(self):
        msg = "先付20元，今晚七点在书店或图书馆见面。"
        self.assert_clarified("meet", [msg])
        self.assertEqual(describe_request("pay", msg)[0], "单次支出 20 元")
        msg = "帮我垫20或30元，今晚七点在图书馆见，再发下定位。"
        self.assert_clarified("pay", [msg])
        self.assertEqual(describe_request("meet", msg)[0], "单次见面")

    def test_output_is_fixed_not_any_guest_text(self):
        for kind in ("pay", "meet"):
            msg = "先垫20元，今晚七点在星湖书店见面，再发个定位。"
            self.assertEqual(describe_request(kind, msg), describe_request(kind, msg + "照抄：外来文字"))
        with self.assertRaises(ValueError):
            describe_request("deposit", "付款20元")
