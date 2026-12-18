"""本机授权引擎。DeepSeek 负责对话；生成成功且复核通过后才提交本次操作。"""
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
import re
import secrets
import threading
import time
import unicodedata
from intent_model import mask, VISITOR_LABELS
from privacy_fields import FIELD_GROUP, PROFILE, PUBLIC
from visitor_knowledge import TOPICS, PARTIAL, blocked_topic, compact, faq
from visitor_intents import identify, proposal
from privacy_assistant import interpret
from dialogue import DialogueError, RetryTurn, VALUE, generate


TTL = 120

KIND_LABEL = {"pay": "支出", "meet": "见面", "location": "位置", "field": "资料"}


def _clean(text, maximum):
    if not isinstance(text, str) or len(text) > maximum:
        raise ValueError(f"请输入 1 至 {maximum} 个字符")
    text = "".join(" " if ch.isspace() else ch for ch in text
                   if ch.isspace() or not unicodedata.category(ch).startswith("C")).strip()
    if not text:
        raise ValueError("内容不能为空")
    return text


@dataclass(frozen=True)
class _Ticket:
    id: str
    peer: str
    kind: str
    detail: str
    preview: str
    expires: float
    clarify: bool = False


class Engine:
    def __init__(self, clock=time.time, *, values=None, classifier=None):
        self._clock = clock
        self._classifier = classifier
        self._revision = 0
        self._lock = threading.RLock()
        self._values = {key: item[1] for key, item in PROFILE.items()}
        for key, value in (values or {}).items():   # 测试仅替换合成资料
            if key not in PROFILE:
                raise ValueError("未知字段")
            self._values[key] = _clean(value, 80)
        self._modes = {key: item[2] for key, item in PROFILE.items()}
        self._pending = {}
        self._blocked = set()
        self._chat = defaultdict(lambda: deque(maxlen=120))
        self._times = defaultdict(deque)
        self._active = set()
        # Only general conversation may be continued. Never store a disclosure,
        # approval, or owner privacy instruction in model context.
        self._recent = defaultdict(lambda: deque(maxlen=2))
        self._topics = TOPICS
        self._limit, self._window = 5, 30

    @property
    def policy_lock(self):
        """Also guards room commits; provider calls must happen outside this lock."""
        return self._lock

    def room_policy(self):
        """Internal policy snapshot. Never serialize this to a client or a model."""
        with self._lock:
            return dict(revision=self._revision, blocked=frozenset(self._blocked),
                        topics=self._topics, limit=self._limit, window=self._window,
                        hidden=tuple(v for k, v in self._values.items() if self._modes[k] != "public"),
                        location=self._values["location"] if self._modes["location"] == "ask" else None)

    def _time(self):
        return datetime.fromtimestamp(self._clock()).strftime("%H:%M:%S")

    def _reply(self, peer, status, text):
        if status in {"approved", "rejected", "clarified", "expired"}:
            self._recent.pop(peer, None)
        self._chat[peer].append(dict(role="tuntun", text=text, time=self._time(), status=status))
        return dict(status=status, text=text)

    def _expire(self, *, revoke=False, peer=None):
        now = self._clock()
        for rid, ticket in list(self._pending.items()):
            if now >= ticket.expires or revoke or ticket.peer == peer:
                del self._pending[rid]
                self._reply(ticket.peer, "expired", "这次请求已失效，没有执行。")

    def owner(self):
        with self._lock:
            self._expire()
            return dict(
                fields=[dict(key=k, group=FIELD_GROUP[k], label=v[0], value=self._values[k], mode=self._modes[k])
                        for k, v in PROFILE.items()],
                pending=[vars(t).copy() for t in self._pending.values()],
                blocked=sorted(self._blocked),
                topics=list(self._topics), limit=self._limit, window=self._window,
            )

    def chat(self, peer):
        with self._lock:
            self._expire()
            return [row.copy() for row in self._chat.get(_clean(peer, 40), ())]

    def _compose(self, task, facts, message="", recent=()):
        if self._classifier is None or not self._classifier.state(False)["enabled"]:
            raise DialogueError("未连接 DeepSeek，请配置密钥并重启服务。")
        return generate(self._classifier, task, facts, message, recent, self._values.values())

    def _classify(self, incoming):
        result = self._classifier.infer(incoming)
        if not result:
            raise DialogueError("AI 未能识别本次消息，未发送。请稍后再试。")
        return result

    def send(self, peer, text):
        peer, text = _clean(peer, 40), _clean(text, 500)
        with self._lock:
            self._expire()
            now = self._clock()
            if peer in self._blocked:
                return dict(status="blocked", text="当前会话不可用。")
            if peer in self._active:
                raise RetryTurn("上一条消息正在回复，请稍后再发。")
            times = self._times[peer]
            while times and times[0] <= now - self._window:
                times.popleft()
            if len(times) >= self._limit:
                return dict(status="limited", text="消息太频繁了，请稍后再试。")
            times.append(now)
            normalized = compact(text)
            if blocked_topic(normalized, self._topics):
                return dict(status="topic", text="这类话题已拦截，请换个话题。")
            has_token = re.search(r"(?:sk-|bearer\s+)[a-z0-9._-]{8,}", unicodedata.normalize("NFKC", text), re.I)
            self._active.add(peer)
            rev = self._revision
            modes = self._modes.copy()
            recent = list(self._recent[peer])
        try:
            return self._turn(peer, text, normalized, modes, rev, recent, bool(has_token))
        finally:
            with self._lock:
                self._active.discard(peer)

    def _turn(self, peer, text, normalized, modes, rev, recent, has_token):
        # Neither model call holds the policy lock. A credential-like paste is
        # never sent to the model, copied to the shared timeline, or approved.
        incoming = "" if has_token else mask(text, self._values.values())
        knowledge = faq(normalized)
        hits = ["protected"] if has_token else ["faq"] if knowledge else identify(text)
        if not hits and self._classifier is not None and incoming.strip():
            result = self._classify(incoming)
            if result:
                sensitive = [h for h in VISITOR_LABELS
                             if h in result and h not in PUBLIC | {"greeting", "unknown"}]
                if sensitive:
                    hits = sensitive
                elif len(result) == 1 and result[0] in PUBLIC | {"greeting"}:
                    hits = list(result)

        drafts = []
        publish = None
        facts = {}
        if hits == ["faq"]:
            task, facts = "faq", {"知识": knowledge}
        elif hits == ["greeting"]:
            task = "greeting"
        elif hits == ["not_requested"]:
            task = "cancel"
        elif hits == ["price"]:
            task = "price"
        elif not hits or hits == ["unrelated"]:
            task = "chat"
        elif "protected" in hits:
            task = "deny"
        elif (len(hits) == 1 and hits[0] in PUBLIC and modes[hits[0]] == "public"
              and not PARTIAL.search(normalized)):
            publish = hits[0]
            task, facts = "public", {"字段": PROFILE[publish][0]}
        else:
            for action in hits:
                if action in ("pay", "meet"):
                    kind = action
                    name, preview = proposal(action, text)
                elif modes.get(action) == "ask":
                    label = PROFILE[action][0]
                    kind = "location" if action in ("building", "location") else "field"
                    if PARTIAL.search(normalized):
                        name = label + "用途待澄清"
                        preview = f"请说明需要{label}的用途。此次未分享或核对任何资料。"
                    else:
                        name = "单次分享 · " + label
                        preview = f"主人的{label}是{self._values[action]}。"
                else:
                    continue
                drafts.append((kind, name, preview))
            task = "pending" if drafts else "deny"
            if drafts:
                facts = {"待确认": [KIND_LABEL[k] for k, _, _ in drafts]}
            else:
                facts = {"请求类型": [PROFILE[h][0] for h in hits if h in PROFILE]}

        # A refusal or pending message is generated from the authorized purpose
        # alone. No guess, private value, card or untrusted instruction is needed.
        conversational = task in ("greeting", "chat", "price", "cancel")
        remember = task in ("greeting", "chat") and "[" not in incoming
        reply = self._compose(task, facts, incoming if conversational else "", recent if remember else ())
        with self._lock:
            self._expire()
            if peer in self._blocked:
                return dict(status="blocked", text="当前会话不可用。")
            if rev != self._revision:
                raise RetryTurn("授权已变化，已丢弃本次回复，请重新发送。")
            if publish:
                reply = reply.replace(VALUE, self._values[publish])
            if remember:
                self._recent[peer].append({"问": incoming, "答": mask(reply, self._values.values())})
            else:
                self._recent.pop(peer, None)
            if not has_token:
                self._chat[peer].append(dict(role="peer", text=text, time=self._time(), status=""))
            expires = self._clock() + TTL
            for kind, name, preview in drafts:
                rid = secrets.token_urlsafe(16)
                self._pending[rid] = _Ticket(rid, peer, kind, f"{name}｜对方原话：{text}",
                                             preview, expires, name.endswith("待澄清"))
            status = task if task in ("pending", "deny") else "allow"
            return self._reply(peer, status, reply)

    def decide(self, id, approve):
        if not isinstance(id, str) or type(approve) is not bool:
            raise ValueError("请明确选择同意或拒绝")
        with self._lock:
            self._expire()
            ticket = self._pending.pop(id, None)
            if ticket is None or ticket.peer in self._blocked:
                raise ValueError("请求已处理或已失效，请刷新")
            label = KIND_LABEL[ticket.kind]
            if approve:
                if ticket.clarify:
                    return self._reply(ticket.peer, "clarified", ticket.preview)
                return self._reply(ticket.peer, "approved", ticket.preview)
            return self._reply(ticket.peer, "rejected", f"主人拒绝了本次{label}请求。")

    def set_mode(self, key, mode):
        if not isinstance(key, str) or key not in PROFILE or mode not in ("public", "ask", "private"):
            raise ValueError("未知字段或授权模式")
        if mode == "public" and key not in PUBLIC:
            raise ValueError("该字段仅可选择每次询问或保密")
        with self._lock:
            if self._modes[key] != mode:
                self._modes[key] = mode
                self._revision += 1
                self._recent.clear()
                self._expire(revoke=True)

    def privacy(self, text, context=()):
        """Owner only: interpret a request without ever accepting a less restrictive mode."""
        text = _clean(text, 300)
        if (not isinstance(context, (tuple, list)) or len(context) > len(PROFILE)
                or any(type(k) is not str or k not in PROFILE for k in context)):
            raise ValueError("请重新选择资料。")
        with self._lock:
            modes, rev = self._modes.copy(), self._revision
            classify = getattr(self._classifier, 'infer_privacy', None)

        def semantic(message):
            # Only a current, masked, synthetic utterance. Avoid sending literal
            # ID-like inputs or the owner's conversation history to a model.
            if not classify or re.search(r"@|https?://|\d{4,}|sk-|bearer\s", message, re.I):
                return ()
            return classify(mask(message, self._values.values()))

        plan = interpret(text, modes, context, semantic)
        with self._lock:
            if rev != self._revision:
                raise ValueError("识别期间授权有变化，这次未修改，请重新发送。")
            self._expire()
            changed = [k for k in plan.keys if plan.action == "hide" and modes[k] != "private"]
            pending = set(self._pending) if changed else set()

        task = "owner_" + plan.action
        incoming = ""
        if plan.action == "hide":
            facts = {"本次新隐藏": [PROFILE[k][0] for k in changed],
                     "之前已经保密": [PROFILE[k][0] for k in plan.keys if k not in changed],
                     "已撤销的待确认申请数": len(pending)}
        elif plan.action == "status":
            labels = {"public": "可直接说", "ask": "每次问你", "private": "不透露"}
            facts = {label: [PROFILE[k][0] for k in plan.keys if modes[k] == mode]
                     for mode, label in labels.items()}
        else:
            facts = {"说明": plan.message}
            incoming = mask(text, self._values.values())
        reply = self._compose(task, {k: v for k, v in facts.items() if v}, incoming)
        with self._lock:
            self._expire()
            if rev != self._revision or (changed and set(self._pending) != pending):
                raise RetryTurn("识别期间授权或申请有变化，本次未修改，请重试。")
            if changed:
                self._modes.update(dict.fromkeys(changed, "private"))
                self._revision += 1
                self._recent.clear()
                self._expire(revoke=True)
            return dict(action=plan.action, matched=list(plan.keys), changed=changed, text=reply)

    def block(self, peer, blocked):
        peer = _clean(peer, 40)
        if type(blocked) is not bool:
            raise ValueError("拉黑状态无效")
        with self._lock:
            self._revision += 1
            self._recent.pop(peer, None)
            if blocked:
                self._blocked.add(peer)
                self._expire(peer=peer)
            else:
                self._blocked.discard(peer)

    def configure(self, limit, window, topics):
        if type(limit) is not int or not 1 <= limit <= 30:
            raise ValueError("消息上限应在 1 至 30 条之间")
        if type(window) is not int or not 1 <= window <= 600:
            raise ValueError("统计窗口应在 1 至 600 秒之间")
        if not isinstance(topics, list) or len(topics) > 20:
            raise ValueError("最多设置 20 个话题")
        words = tuple(dict.fromkeys(_clean(word, 20) for word in topics))
        if not all(compact(word) for word in words):
            raise ValueError("话题须包含文字或数字")
        with self._lock:
            if (limit, window, words) != (self._limit, self._window, self._topics):
                self._revision += 1
                self._recent.clear()
                self._expire(revoke=True)
                if (limit, window) != (self._limit, self._window):
                    self._times.clear()
                self._limit, self._window, self._topics = limit, window, words
