"""仅使用模拟 HTTP，验证两种用途、服务方隔离及异常返回。"""
import json
import os
import unittest
from unittest.mock import patch

from policy_fixture import DENY, Engine, PENDING, UNKNOWN
from intent_model import IntentModel, MODEL, PRIVACY_SYSTEM, SYSTEM, mask, parse
import model_key
from privacy_fields import PROFILE


def envelope(content):
    return {"model": MODEL, "choices": [
        {"finish_reason": "stop", "message": {"role": "assistant", "content": content}}
    ]}


class DeepSeekTests(unittest.TestCase):
    @patch("intent_model.http.client.HTTPSConnection")
    def test_both_roles_use_deepseek_json(self, connect):
        transport = connect.return_value
        response = transport.getresponse.return_value
        response.status = 200
        m = IntentModel("mock")
        for fn, system, result, expected in (
            (m.infer, SYSTEM, {"intents": ["pay", "meet", "location"]}, ("pay", "meet", "location")),
            (m.infer_privacy, PRIVACY_SYSTEM, {"fields": ["birthday", "hobby"]}, ("hobby", "birthday")),
        ):
            response.read.return_value = json.dumps(envelope(json.dumps(result))).encode()
            self.assertEqual(fn("虚构来信"), expected)
            self.assertEqual(connect.call_args.args[0], "api.deepseek.com")
            method, endpoint, body, headers = transport.request.call_args.args
            self.assertEqual((method, endpoint), ("POST", "/chat/completions"))
            self.assertEqual(headers["Authorization"], "Bearer mock")
            payload = json.loads(body)
            self.assertEqual(payload["model"], "deepseek-flash")
            self.assertEqual(payload["thinking"], {"type": "disabled"})
            self.assertEqual(payload["response_format"], {"type": "json_object"})
            self.assertEqual(payload["messages"], [
                {"role": "system", "content": system}, {"role": "user", "content": "虚构来信"}
            ])
            for _, value, _ in PROFILE.values():
                self.assertNotIn(value, str(payload))
        self.assertEqual(m.state()["success"], 2)

    def test_legacy_provider_key_is_not_reused(self):
        self.assertEqual(model_key.TARGET, "Tuntun12/api.deepseek.com/deepseek-flash")
        with patch.dict(os.environ, {"TUNTUN_API_KEY": "old-mock"}, clear=True):
            with patch.object(model_key.os, "name", "posix"):
                self.assertEqual(model_key.read_key(), "")
                os.environ["DEEPSEEK_API_KEY"] = " fake-mock "
                self.assertEqual(model_key.read_key(), "fake-mock")

    def test_model_cannot_approve_or_apply_unfounded_bulk_change(self):
        m = IntentModel("mock", lambda k, t: json.dumps({"fields": list(PROFILE)}))
        e = Engine(classifier=m)
        before = e.owner()
        self.assertEqual(e.privacy("请隐藏我的星光印记")["action"], "chat")
        self.assertEqual(e.owner(), before)
        self.assertEqual(m.state()["calls"], 1)
        for labels in (["approve"], ["unknown", "location"], ["greeting", "pay"], ["private"]):
            with self.assertRaises(ValueError):
                parse(json.dumps({"intents": labels}))

    def test_24_visitor_model_fields_still_obey_local_policy(self):
        for key in PROFILE:
            with self.subTest(key=key):
                m = IntentModel("mock", lambda k, t: json.dumps({"intents": [key]}))
                e = Engine(classifier=m)
                e.set_mode(key, "private")
                self.assertEqual(e.send("小禾", "语义识别示例")["text"], DENY)
                self.assertFalse(e.owner()["pending"])
                e.set_mode(key, "ask")
                self.assertEqual(e.send("小禾", "语义识别示例")["text"], PENDING)
                item, = e.owner()["pending"]
                self.assertIn(PROFILE[key][0], item["preview"])
                self.assertNotIn(PROFILE[key][1], str(e.chat("小禾")))
                self.assertEqual(m.state()["success"], 2)

    @patch("intent_model.http.client.HTTPSConnection")
    def test_http_errors_and_invalid_outputs_do_not_authorize(self, connect):
        response = connect.return_value.getresponse.return_value
        valid = envelope('{"intents":["pay"]}')
        tool_call = envelope('{"intents":["pay"]}')
        tool_call["choices"][0]["message"]["tool_calls"] = [{"type": "function"}]
        for code, content in (
            (401, b""), (402, b""), (429, b""), (500, b""), (307, b""),
            (200, b""), (200, json.dumps(tool_call).encode()),
            (200, json.dumps({**valid, "choices": valid["choices"] * 2}).encode()),
            (200, json.dumps(valid).encode() + b" " * 131072),
        ):
            response.status, response.read.return_value = code, content
            m = IntentModel("fake-mock")
            e = Engine(classifier=m)
            self.assertEqual(e.send("小禾", "语义识别示例")["text"], UNKNOWN)
            self.assertFalse(e.owner()["pending"])
            self.assertEqual(m.state()["state"], "error")
            self.assertNotIn("fake-mock", str(m.state()))
            e.send("小禾", "请帮我垫20元，今晚七点在书店见面，再发个定位")
            self.assertEqual([t["kind"] for t in e.owner()["pending"]], ["pay", "meet", "location"])
            self.assertEqual(m.state()["calls"], 1)

    def test_obfuscated_data_is_masked_before_inference(self):
        inputs = ["云 小-满", "ＸｉＡＯＭＡＮ@example.invalid", "DEMO-ID-0021", "雾鲸·广场北门", "羽 毛 球"]
        for text in inputs:
            self.assertEqual(mask(text, [row[1] for row in PROFILE.values()]), "[资料]")
        self.assertNotIn("example", mask("发到guest@example.invalid", []))
