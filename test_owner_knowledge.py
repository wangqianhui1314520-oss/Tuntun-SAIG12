"""主人端本地语义回归：只用虚构字段与模拟分类器。"""
from unittest import TestCase
from unittest.mock import Mock

from policy_fixture import Engine
from privacy_fields import GROUPS, PROFILE


class OwnerKnowledgeTests(TestCase):
    def setUp(self):
        # If an unclear instruction reaches this deliberately over-eager
        # classifier, the state/pending checks below must catch it.
        self.model = Mock()
        self.model.infer_privacy.return_value = tuple(PROFILE)
        self.e = Engine(classifier=self.model)

    def tearDown(self):
        self.model.infer_privacy.assert_not_called()

    def test_an_alias_for_each_field_is_local_and_unambiguous(self):
        aliases = (
            "绰号", "业余消遣", "姓啥", "是女生吗", "诞辰", "年岁",
            "通话号码", "weixin", "Ｑ号", "mailbox",
            "哪所高校", "所属院系", "班别", "校园卡编号", "早八", "考试名次",
            "幢号", "楼层", "当前方位", "来自哪里",
            "公民身份号码", "储蓄账户", "用药记录", "家里有几个人",
        )
        self.assertEqual(len(aliases), len(PROFILE))
        for field, alias in zip(PROFILE, aliases):
            with self.subTest(alias=alias):
                result = self.e.privacy(alias)
                self.assertEqual(result["action"], "status")
                self.assertEqual(result["matched"], [field])
                self.assertEqual(result["changed"], [])

    def test_status_and_hypothetical_questions_do_not_revoke_consent(self):
        self.e.send("访客", "发个定位")
        before = self.e.owner()
        self.assertEqual(len(before["pending"]), 1)
        for message in (
            "位置保密了吗？", "我需要隐藏爱好吗？", "爱好是否已经隐藏", "还有楼栋呢？",
            "如果我说隐藏所有信息，会怎样？", "假设我隐藏昵称", "同学让我隐藏爱好",
            "请翻译：隐藏所有信息", "老师说“别公开昵称”", "我没有说要隐藏爱好",
            "不要再不公开我的昵称", "别不告诉别人我的爱好", "别隐藏我的昵称，课表和爱好",
            "这些宠物照片也隐藏", "如何把楼栋藏起来？", "我的头像是否保密？",
        ):
            with self.subTest(message=message):
                result = self.e.privacy(message, context=["nickname", "location"])
                self.assertNotEqual(result["action"], "hide")
                self.assertEqual(self.e.owner(), before)

    def test_unknown_or_incomplete_exceptions_never_expand(self):
        for message in (
            "除了昵称、宠物照片，其他都隐藏", "只公开昵称和头像", "只保留昵称，头像",
            "除了爱好，隐藏所有奖状", "隐藏全部资料，除了昵称和旅游照片",
            "隐藏所有信息，爱好及宠物照片除外", "除了微信，别透露宠物名字",
            "除了昵称，隐藏", "只公开昵称/头像", "这些也藏起来",
        ):
            with self.subTest(message=message):
                before = self.e.owner()
                self.assertEqual(self.e.privacy(message)["action"], "chat")
                self.assertEqual(self.e.owner(), before)

    def test_precise_local_requests_and_clause_scope(self):
        for message, keys in (
            ("能帮我把爱好保密吗？", ("hobby",)),
            ("不要告诉别人我平时爱玩啥", ("hobby",)),
            ("别向陌生人透露联系方式", GROUPS["联系方式"]),
            ("我不想透露社交账号、收货地址和上课安排", ("wechat", "qq", "schedule", "address")),
            ("不希望陌生人知道我的去向和常住地", ("location", "address")),
            ("把身份认证资料设为不透露", ("realname", "student_id", "idcard")),
            ("电话和ＱＱ，邮箱不要动，楼栋保密", ("building",)),
            ("隐藏昵称、爱好，微信留着", ("nickname", "hobby")),
            ("爱好保密，昵称、楼栋不要动", ("hobby",)),
            ("昵称和爱好不用隐藏；位置和楼栋不透露", ("building", "location")),
            ("隐藏昵称。爱好。楼栋保持现状。", ("nickname",)),
            ("除了昵称和手机号以外，把联系方式都保密", ("wechat", "qq", "email")),
        ):
            with self.subTest(message=message):
                for key in PROFILE:
                    self.e.set_mode(key, "ask")
                result = self.e.privacy(message)
                self.assertEqual(result["action"], "hide")
                self.assertEqual(result["changed"], list(keys))
                self.assertEqual(result["matched"], list(keys))
                for item in self.e.owner()["fields"]:
                    self.assertEqual(item["mode"], "private" if item["key"] in keys else "ask")

    def test_named_exceptions_never_open_existing_private_fields(self):
        self.e.set_mode("nickname", "private")
        result = self.e.privacy("除了绰号和社交媒体之外，其余资料都保密")
        exceptions = {"nickname", "wechat", "qq"}
        self.assertEqual(result["matched"], [k for k in PROFILE if k not in exceptions])
        self.assertTrue(all(row["mode"] == "private" for row in self.e.owner()["fields"]))

    def test_new_context_phrases_only_apply_the_prior_selection(self):
        selected = self.e.privacy("哪几个要先问我？")
        self.assertEqual(selected["matched"], ["building", "location"])
        hidden = self.e.privacy("这几条也一起保密", selected["matched"])
        self.assertEqual(hidden["changed"], selected["matched"])
        self.assertEqual(self.e.privacy("现在能公开什么？")["matched"], ["nickname", "hobby"])
