"""主人隐私助手：只用虚构资料、模拟推理和临时回环 HTTP 服务。"""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import threading
from unittest import TestCase
from unittest.mock import Mock

from policy_fixture import Engine
from intent_model import IntentModel
from privacy_fields import GROUPS, PROFILE
from policy_fixture import Demo, PEERS


def modes(state):
    return {item["key"]: item["mode"] for item in state["fields"]}


class PrivacyTests(TestCase):
    def setUp(self):
        self.e = Engine()

    def command(self, text, action, keys=(), context=()):
        """核对实际权限差异，不能只看助手自述。无改动时连待确认请求也要保留。"""
        before = self.e.owner()
        result = self.e.privacy(text, context)
        self.assertEqual(result["action"], action)
        self.assertEqual(result["matched"], list(keys))
        expected = modes(before)
        changed = [k for k in keys if action == "hide" and expected[k] != "private"]
        self.assertEqual(result["changed"], changed)
        expected.update(dict.fromkeys(changed, "private"))
        after = self.e.owner()
        self.assertEqual(modes(after), expected)
        if not changed:
            self.assertEqual(after, before)
        self.assertTrue(result["text"].strip())
        for field in before["fields"]:
            self.assertNotIn(field["value"], result["text"])
        return result

    def test_each_label_alone_is_an_exact_read_only_query(self):
        for key, (label, _, _) in PROFILE.items():
            with self.subTest(label=label):
                self.command(label, "status", [key])
        for text, key in (("微信号码", "wechat"), ("ＱＱ邮箱地址", "email"),
                          ("宿舍楼", "building"), ("校园卡号", "student_id")):
            with self.subTest(text=text):
                self.command(text, "status", [key])

    def test_query_followup_and_addition_use_explicit_context(self):
        query = self.command("查一下定位、爱好和手机号的权限", "status",
                             ["hobby", "phone", "location"])
        for label in ("可直接说", "每次问你", "不透露"):
            self.assertIn(label, query["text"])
        context = query["matched"]
        self.command("这些也藏起来", "chat")  # 服务端不沿用上一轮的选择
        self.command("好的", "chat", context=context)
        self.command("昵称", "status", ["nickname"], context)
        self.command("这些也藏起来", "hide", context, context=context)
        self.command("还有楼栋", "hide", ["building"], context)
        self.command("目前还能公开哪些？", "status", ["nickname"])

    def test_group_and_single_field_overlap_deduplicates_in_display_order(self):
        for key in PROFILE:
            self.e.set_mode(key, "ask")
        for group, keys in GROUPS.items():
            with self.subTest(group=group):
                self.command(f"隐藏{group}，还有{PROFILE[keys[0]][0]}", "hide", keys)
        self.command("别告诉别人我的微信、ＱＱ、电子邮箱和电话", "hide", GROUPS["联系方式"])

    def test_question_and_manual_changes_never_grant_access(self):
        self.e.set_mode("nickname", "private")
        for text in ("公开昵称和电话", "把昵称恢复为公开", "手机号改成每次问我",
                     "不用隐藏爱好", "不要把楼栋藏起来", "取消保密手机号", "先别改，隐藏位置"):
            with self.subTest(text=text):
                self.command(text, "chat", context=["location"])
        self.command("爱好已经隐藏了吗？", "status", ["hobby"])
        self.command("如何隐藏楼栋？", "status", ["building"])
        self.command("不要公开楼栋", "hide", ["building"])

    def test_negation_is_limited_to_its_own_clause(self):
        for text, keys in (
            ("别隐藏昵称，但把爱好藏起来", ["hobby"]),
            ("微信可以给，但别告诉别人我在哪栋楼住", ["building"]),
            ("隐藏爱好和微信，昵称不要动", ["hobby", "wechat"]),
            ("爱好不用改，隐藏楼栋", ["building"]),
            ("手机号可以公开，但定位不能告诉别人", ["location"]),
        ):
            with self.subTest(text=text):
                self.e = Engine()
                self.e.set_mode("wechat", "ask")
                self.command(text, "hide", keys)

    def test_exception_excludes_fields_without_making_them_public(self):
        self.e.set_mode("nickname", "private")
        self.command("除了昵称、爱好以外，其他都隐藏", "hide",
                     [k for k in PROFILE if k not in ("nickname", "hobby")])

    def test_except_and_only_never_relax_a_field(self):
        self.e.set_mode("nickname", "private")
        self.command("联系方式都保密，邮箱除外", "hide", ["phone", "wechat", "qq"])
        self.command("现在还有哪些没隐藏？", "status", ["hobby", "building", "location"])
        self.command("只允许公开昵称", "hide", [k for k in PROFILE if k != "nickname"])
        self.assertEqual(set(modes(self.e.owner()).values()), {"private"})

    def test_natural_privacy_phrases(self):
        for text, keys in (
            ("把爱好和课表藏一下", ["hobby", "schedule"]),
            ("不允许公开我的爱好、楼栋和电话", ["hobby", "phone", "building"]),
            ("我目前的实时位置不要给别人看", ["location"]),
            ("隐藏全部联系方式，除了邮箱", ["phone", "wechat", "qq"]),
            ("别透露我的爱好、微信、课表、楼栋和实时位置。",
             ["hobby", "wechat", "schedule", "building", "location"]),
        ):
            with self.subTest(text=text):
                self.command(text, "hide", keys)

    def test_unknown_category_or_exception_does_not_expand_to_everything(self):
        for text in ("把所有宠物照片都隐藏", "除了宠物照片，其他都隐藏", "隐藏所有信息，除了宠物照片"):
            with self.subTest(text=text):
                self.command(text, "chat")

    def test_only_actual_policy_changes_invalidate_all_pending_approvals(self):
        a, b = PEERS
        self.e.send(a, "发个定位")
        self.e.send(b, "帮我垫20元，你住哪栋楼？")
        tickets = self.e.owner()["pending"]
        self.assertEqual(len(tickets), 3)
        self.command("目前有哪些需要每次问我？", "status", ["building", "location"])
        self.command("隐藏手机号", "hide", ["phone"])
        self.command("隐藏楼栋和定位", "hide", ["building", "location"])
        self.assertEqual(self.e.owner()["pending"], [])
        self.assertEqual(self.e.send(a, "发个定位")["status"], "deny")
        self.e.set_mode("location", "ask")
        for ticket in tickets:
            with self.assertRaises(ValueError):
                self.e.decide(ticket["id"], True)
            self.assertNotIn(ticket["preview"], str(self.e.chat(ticket["peer"])))
        for peer, count in ((a, 1), (b, 2)):
            self.assertEqual(sum(m["status"] == "expired" for m in self.e.chat(peer)), count)

    def test_semantic_fallback_receives_only_masked_current_utterance(self):
        visitor = Mock(return_value='{"intents":["unknown"]}')
        owner = Mock(return_value='{"fields":["hobby"]}')
        model = IntentModel("mock", visitor, privacy_transport=owner)
        self.e = Engine(classifier=model, values={"hobby": "星光印记"})
        self.e.send(PEERS[0], "你好")
        self.command("楼栋", "status", ["building"])
        self.command("不要隐藏爱好", "chat")
        self.command("隐藏昵称", "hide", ["nickname"])
        self.command("请保密我的星光印记", "hide", ["hobby"])
        owner.assert_called_once_with("mock", "请保密我的[资料]")
        visitor.assert_not_called()

    def test_literal_identifiers_never_reach_the_fallback(self):
        model = Mock(spec=IntentModel)
        model.infer_privacy.return_value = ("hobby",)
        self.e = Engine(classifier=model)
        for sample in ("demo@example.invalid", "https://example.invalid/demo", "000000", "Bearer DEMO"):
            with self.subTest(sample=sample):
                self.command("请隐藏 " + sample, "chat")
        model.infer_privacy.assert_not_called()

    def test_model_failure_cannot_apply_a_partial_change(self):
        outcomes = [TimeoutError(), '{"fields":["nickname","bad"]}',
                    '{"fields":["hobby"],"mode":"public"}', '{"fields":[]}']
        owner = Mock(side_effect=outcomes)
        self.e = Engine(classifier=IntentModel("mock", owner))
        self.e.send(PEERS[0], "发个定位")
        for outcome in outcomes:
            with self.subTest(outcome=outcome):
                self.command("请保密我的星光印记", "chat")
        self.assertEqual(owner.call_count, len(outcomes))


class PrivacyHTTPTests(TestCase):
    def setUp(self):
        self.model = Mock(spec=IntentModel)
        self.model.state.return_value = {"enabled": True}
        self.model.infer.return_value = self.model.infer_privacy.return_value = ()
        self.demo = Demo(model=self.model)
        thread = threading.Thread(target=self.demo.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.demo.server_close)
        self.addCleanup(self.demo.shutdown)

    def call(self, path, body=None, *, owner=False, status=200):
        headers = {"Content-Type": "application/json"}
        if owner:
            headers["Authorization"] = "Bearer " + self.demo.owner_key
        conn = HTTPConnection("127.0.0.1", self.demo.server_port, timeout=4)
        try:
            data = json.dumps(body).encode() if body is not None else None
            conn.request("POST" if data else "GET", "/api/" + path, data, headers)
            response = conn.getresponse()
            result = json.loads(response.read())
            self.assertEqual(response.status, status, result)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return result
        finally:
            conn.close()

    def test_guest_cannot_query_or_modify_privacy_even_with_context(self):
        before = self.call("state", owner=True)
        for text in ("目前隐藏了哪些？", "这些也藏起来", "请保密我的星光印记"):
            payload = {"text": text, "owner": True, "context": ["hobby"]}
            self.assertEqual(set(self.call("privacy", payload, status=403)), {"error"})
        self.assertEqual(self.call("state", owner=True), before)
        self.model.infer_privacy.assert_not_called()

    def test_visitor_chat_never_executes_an_owner_command(self):
        before = self.call("state", owner=True)
        self.call("send", {"peer": PEERS[0], "text": "隐藏昵称和爱好", "context": ["hobby"]})
        self.assertEqual(self.call("state", owner=True)["fields"], before["fields"])
        self.model.infer_privacy.assert_not_called()

    def test_owner_commands_are_not_visitor_messages(self):
        self.call("send", {"peer": PEERS[0], "text": "你好"})
        guest = self.call("state")
        query = self.call("privacy", {"text": "昵称和爱好"}, owner=True)
        self.assertEqual(query["action"], "status")
        hide = self.call("privacy", {"text": "这些也藏起来", "context": query["matched"]}, owner=True)
        self.assertEqual(set(hide), {"action", "matched", "changed", "text"})
        self.assertEqual(hide["action"], "hide")
        self.assertEqual(hide["matched"], ["nickname", "hobby"])
        self.assertEqual(hide["changed"], hide["matched"])
        self.assertEqual(self.call("state"), guest)
        self.assertEqual(self.call("state", owner=True)["chat"], guest["chat"])
        self.assertEqual(self.demo.engine.chat(PEERS[1]), [])
        self.assertEqual(self.call("send", {"peer": PEERS[0], "text": "爱好是什么？"})["status"], "deny")

    def test_invalid_input_rejected_before_inference_or_mutation(self):
        before = self.call("state", owner=True)
        for text in (None, 42, "", "  ", "字" * 301):
            self.call("privacy", {"text": text}, owner=True, status=400)
        for context in (None, "nickname", ["hobby", "bad"], [False], [{}], ["hobby"] * (len(PROFILE) + 1)):
            self.call("privacy", {"text": "这些也藏起来", "context": context}, owner=True, status=400)
        self.assertEqual(self.call("state", owner=True), before)
        self.model.infer_privacy.assert_not_called()

    def test_manual_edit_or_reset_wins_over_inflight_semantic_result(self):
        started, release = threading.Event(), threading.Event()

        def paused(text):
            started.set()
            release.wait(5)
            return ("hobby",)

        self.model.infer_privacy.side_effect = paused
        with ThreadPoolExecutor(max_workers=1) as pool:
            for path, payload, status in (("mode", {"key": "nickname", "mode": "private"}, 400),
                                          ("reset", {}, 409)):
                with self.subTest(path=path):
                    started.clear()
                    release.clear()
                    work = pool.submit(self.call, "privacy", {"text": "请保密我的星光印记"},
                                       owner=True, status=status)
                    try:
                        self.assertTrue(started.wait(2))
                        self.call(path, payload, owner=True)
                    finally:
                        release.set()
                    self.assertIn("error", work.result(timeout=5))
                    current = modes(self.call("state", owner=True))
                    self.assertEqual(current["hobby"], "public")
                    self.assertEqual(current["nickname"], "private" if path == "mode" else "public")
