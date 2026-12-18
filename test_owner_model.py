"""Offline tests for owner classification. Responses and transports are synthetic."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import Mock, patch

from intent_model import (
    MODEL, PRIVACY_FIELDS, PRIVACY_SYSTEM, SYSTEM, IntentModel, mask, parse, parse_privacy,
)


class OwnerModelTests(TestCase):
    def test_owner_schema_is_separate_and_closed(self):
        fields = tuple(("nickname hobby realname gender birthday age phone wechat qq email "
                        "school major classroom student_id schedule grades building room "
                        "location address idcard bank health family").split())
        self.assertEqual(PRIVACY_FIELDS, fields)
        self.assertEqual(parse_privacy(json.dumps({"fields": fields[::-1]})), fields)
        self.assertEqual(parse_privacy('```json\n{"fields":["qq","age","qq"]}\n```'), ("age", "qq"))
        with self.assertRaises(ValueError):
            parse('{"fields":["phone"]}')
        for invalid in ('{"intents":["phone"]}', '{"fields":["phone","pay"]}',
                        '{"fields":["public"]}', '{"fields":["unknown"]}', '{"fields":[1]}',
                        '{"fields":"room"}', '{"fields":["room"],"mode":"private"}',
                        '{"fields":[],"fields":["phone"]}', '解释：{"fields":["age"]}',
                        ' ' * 512 + '{"fields":[]}'):
            with self.subTest(raw=invalid), self.assertRaises(ValueError):
                parse_privacy(invalid)

    def test_injected_transports_and_empty_success(self):
        visitor = Mock(return_value='{"intents":["greeting"]}')
        owner = Mock(side_effect=['{"fields":["bank","wechat"]}', '{"fields":[]}', '{"fields":["bad"]}'])
        model = IntentModel("mock", visitor, privacy_transport=owner)
        self.assertEqual(model.infer("你好"), ("greeting",))
        text = "别跟人说我的微信和银行卡号"
        self.assertEqual(model.infer_privacy(text), ("wechat", "bank"))
        owner.assert_called_once_with("mock", text)
        self.assertEqual(model.infer_privacy("微信需要保密吗？"), ())
        self.assertEqual(model.state()["state"], "online")
        self.assertEqual(model.state()["last"], [])
        self.assertEqual(model.infer_privacy("隐藏生日"), ())
        self.assertEqual(model.state()["state"], "error")
        self.assertEqual(model.state()["success"], 3)
        self.assertEqual(model.state()["calls"], 4)
        visitor.assert_called_once_with("mock", "你好")
        self.assertEqual(model.state(False), {"enabled": True, "model": MODEL})

    @patch("intent_model.http.client.HTTPSConnection")
    def test_production_routes_only_send_one_masked_message(self, connect):
        conn = connect.return_value
        response = conn.getresponse.return_value
        response.status = 200
        model = IntentModel("mock")
        owner_text = mask("别说我叫小满，也别公开电话 000-0000", ["小满"])
        for infer, prompt, text, content, labels in (
                (model.infer, SYSTEM, "之前的来信", '{"intents":["unknown"]}', ("unknown",)),
                (model.infer_privacy, PRIVACY_SYSTEM, owner_text, '{"fields":["phone"]}', ("phone",))):
            choice = {"finish_reason": "stop", "message": {"content": content}}
            response.read.return_value = json.dumps({"model": MODEL, "choices": [choice]}).encode()
            self.assertEqual(infer(text), labels)
            payload = json.loads(conn.request.call_args.args[2])
            self.assertEqual(payload["model"], MODEL)
            self.assertEqual(payload["messages"], [{"role": "system", "content": prompt},
                                                   {"role": "user", "content": text}])
        self.assertNotEqual(SYSTEM, PRIVACY_SYSTEM)
        self.assertNotIn("小满", str(payload))
        self.assertNotIn("000-0000", str(payload))
        self.assertEqual(conn.close.call_count, 2)

    def test_shared_switch_and_budget(self):
        transport = Mock(return_value='{"fields":["age"]}')
        model = IntentModel("mock", transport, call_limit=80)
        model.switch(False)
        self.assertEqual(model.infer_privacy("隐藏年龄"), ())
        transport.assert_not_called()
        model.switch(True)
        self.assertEqual(model.state()["state"], "ready")
        for _ in range(80):
            self.assertEqual(model.infer_privacy("隐藏年龄"), ("age",))
        self.assertEqual(model.infer("来信"), ())
        self.assertEqual(model.infer_privacy("隐藏年龄"), ())
        self.assertEqual(transport.call_count, 80)
        self.assertEqual(model.state()["calls"], 80)

    def test_late_result_after_switch_or_timeout_is_discarded(self):
        started, release = threading.Event(), threading.Event()

        def paused(key, text):
            started.set()
            release.wait(2)
            return '{"fields":["phone"]}'

        model = IntentModel("mock", privacy_transport=paused)
        with ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(model.infer_privacy, "隐藏手机号")
            self.assertTrue(started.wait(1))
            model.switch(False)
            model.switch(True)
            release.set()
            self.assertEqual(work.result(), ())
        self.assertEqual(model.state()["state"], "ready")
        release.clear()
        model = IntentModel("mock", deadline=.04, privacy_transport=paused)
        self.assertEqual(model.infer_privacy("隐藏手机号"), ())
        release.set()
        self.assertEqual(model.state()["state"], "error")
        self.assertEqual(model.state()["success"], 0)
