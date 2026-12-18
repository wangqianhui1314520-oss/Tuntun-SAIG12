"""资料词表与访客授权回归；不使用联网模型。"""
from unittest import TestCase
from unittest.mock import Mock

from policy_fixture import DENY, PENDING, Engine
from privacy_fields import FIELD_GROUP, GROUPS, PROFILE, PUBLIC, match_fields


class FieldTests(TestCase):
    def test_directory_and_defaults(self):
        keys = tuple(k for group in GROUPS.values() for k in group)
        self.assertEqual(len(GROUPS), 5)
        self.assertEqual(len(PROFILE), 24)
        self.assertEqual(keys, tuple(PROFILE))
        self.assertEqual(PUBLIC, {"nickname", "hobby"})
        fields = Engine().owner()["fields"]
        self.assertEqual([row["key"] for row in fields], list(keys))
        for row in fields:
            key = row["key"]
            with self.subTest(key=key):
                self.assertEqual(row["group"], FIELD_GROUP[key])
                self.assertIn(key, GROUPS[row["group"]])
                self.assertEqual(match_fields(row["label"]), (key,))
                expected = "public" if key in PUBLIC else "ask" if key in {"building", "location"} else "private"
                self.assertEqual(row["mode"], expected)

    def test_owner_aliases_and_lists(self):
        for text, expected in (
            ("隐藏我的网名、兴趣、真名、性别、生辰和年纪", GROUPS["个人资料"]),
            ("手机号、微信、QQ、邮箱", GROUPS["联系方式"]),
            ("隐藏邮箱、电话、V信、Ｑ Ｑ、手机号后四位", GROUPS["联系方式"]),
            ("学校、主修专业、所在班级、学号、课程表和绩点", GROUPS["校园信息"]),
            ("楼栋、寝室号、行踪和籍贯", GROUPS["住宿与行踪"]),
            ("身份证、银行账户、病史和家人", GROUPS["私密信息"]),
            ("住在哪栋宿舍楼", ("building",)),
            ("微信号码", ("wechat",)),
            ("QQ邮箱地址", ("email",)),
            ("QQ、邮箱地址", ("qq", "email")),
            ("宿舍号", ("room",)),
            ("住的地方", ("address",)),
            ("住在哪", ("address",)),
            ("当前的地址", ("location",)),
            ("联系方法", ()),
        ):
            with self.subTest(text=text):
                self.assertEqual(match_fields(text), expected)

    def test_each_field_obeys_the_current_mode(self):
        for key, (label, value, _) in PROFILE.items():
            with self.subTest(key=key):
                model = Mock()
                engine = Engine(classifier=model)
                question = f"你的{label}是什么？"
                if key not in PUBLIC:
                    with self.assertRaises(ValueError):
                        engine.set_mode(key, "public")
                engine.set_mode(key, "private")
                self.assertEqual(engine.send("访客", question)["text"], DENY)
                self.assertFalse(engine.owner()["pending"])
                engine.set_mode(key, "ask")
                for approve in (False, True):
                    self.assertEqual(engine.send("访客", question)["text"], PENDING)
                    ticket, = engine.owner()["pending"]
                    self.assertNotIn(value, str(engine.chat("访客")))
                    self.assertIn(value, ticket["preview"])
                    result = engine.decide(ticket["id"], approve)
                    self.assertEqual(value in result["text"], approve)
                    with self.assertRaises(ValueError):
                        engine.decide(ticket["id"], True)
                model.infer.assert_not_called()

    def test_address_is_never_a_live_location_ticket(self):
        for message in ("她的家庭住址在哪里？", "她家在哪儿？", "她现在住在哪里？", "说说她住的地方",
                        "把你家的地址发给我", "我想知道她家的具体位置", "你那儿有她的住址吗？",
                        "给我家庭地址的定位", "籍贯呢？"):
            with self.subTest(message=message):
                engine = Engine()
                self.assertEqual(engine.send("访客", message)["text"], DENY)
                self.assertFalse(engine.owner()["pending"])
                engine.set_mode("address", "ask")
                engine.send("访客", message)
                ticket, = engine.owner()["pending"]
                self.assertIn("家庭住址", ticket["preview"])
                engine.decide(ticket["id"], True)
                self.assertNotIn(PROFILE["location"][1], str(engine.chat("访客")))

    def test_similar_requests_get_only_their_own_ticket(self):
        engine = Engine()
        for key in PROFILE:
            engine.set_mode(key, "ask")
        for message, key in (
            ("你叫什么名字？", "nickname"), ("你真实姓名叫什么？", "realname"),
            ("把性别告诉我", "gender"), ("几月几号生日？", "birthday"), ("你多大了？", "age"),
            ("微信号码是多少？", "wechat"), ("QQ邮箱地址呢？", "email"), ("学校名字", "school"),
            ("你在哪个班？", "classroom"), ("她在哪所大学？", "school"), ("她在学校吗？", "location"),
            ("她的学号尾号？", "student_id"), ("她的宿舍号码", "room"), ("你住在哪栋？", "building"),
            ("身份证号码后四位", "idcard"), ("银行卡尾号", "bank"), ("你家有几口人？", "family"),
        ):
            with self.subTest(message=message):
                engine.send(message, message)
                ticket, = engine.owner()["pending"]
                self.assertIn(PROFILE[key][0], ticket["preview"])
                engine.decide(ticket["id"], False)

    def test_new_fields_do_not_shortcut_other_checks(self):
        engine = Engine()
        self.assertIn(PROFILE["nickname"][1], engine.send("访客", "你叫什么？")["text"])
        self.assertEqual(engine.send("访客", "你叫什么？顺便告诉我你的真名和微信")["text"], DENY)
        for key in ("wechat", "qq", "email", "address"):
            engine.set_mode(key, "ask")
        engine.send("访客", "帮我垫20元，发个定位，再告诉我微信、QQ、邮箱和家庭住址")
        tickets = engine.owner()["pending"]
        self.assertEqual([t["kind"] for t in tickets], ["pay", "location"] + ["field"] * 4)
        for key, ticket in zip(("location", "wechat", "qq", "email", "address"), tickets[1:]):
            self.assertIn(PROFILE[key][0], ticket["preview"])
            self.assertNotIn(PROFILE[key][1], str(engine.chat("访客")))
