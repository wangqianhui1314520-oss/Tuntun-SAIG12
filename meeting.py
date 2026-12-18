"""One owner-only meeting per demo. No browser timer is allowed to drive a turn."""
from collections import deque
from copy import deepcopy
from datetime import datetime
import secrets
import threading
import time

from dialogue import DialogueError, RetryTurn
from engine import KIND_LABEL, TTL
from meeting_model import check_boundaries
from meeting_rules import (KINDS, check_generated, delegates, describe, input_text,
                           requests_for, scrub)
from visitor_knowledge import blocked_topic, compact


class MeetingRoom:
    def __init__(self, engine, model, *, interval=1.25, clock=time.time):
        self.engine = engine
        self.model = model
        self._interval = interval
        self._clock = clock
        self._cv = threading.Condition(engine.policy_lock)
        self._closed = False
        self._thread = None
        self._version = 0
        self._policy = engine.room_policy()
        self._agents = delegates()
        self._state = dict(id="", mode="meeting", status="idle", topic="", turn=0, limit=12,
                           messages=[], tickets=[], decisions=[], reason="", error="",
                           speaker="", summary="")
        self._sent = {}

    def _hidden(self):
        return self._policy["hidden"] + tuple(v for a in self._agents for v in a.private)

    def _wake(self):
        self._version += 1
        self._cv.notify_all()

    def close(self):
        with self._cv:
            self._closed = True
            self._wake()

    def snapshot(self):
        with self._cv:
            self._sync()
            self._expire()
            return dict(deepcopy(self._state), agents=[a.public() for a in self._agents])

    def sync_policy(self):
        with self._cv:
            self._sync()

    def _sync(self):
        current = self.engine.room_policy()
        if current["revision"] == self._policy["revision"]:
            return
        self._policy = current
        if self._state["status"] in ("idle", "ended"):
            return
        self._expire(revoke=True)
        self._votes.clear()
        self._state.update(speaker="", error="")
        if any(a.owner in current["blocked"] for a in self._agents):
            self._state.update(status="ended", reason="有参会联系人已被拉黑，讨论已终止。")
        elif any(blocked_topic(compact(line), current["topics"]) for line in
                 [self._state["topic"], *(m["text"] for m in self._state["messages"])]):
            self._state.update(status="ended", reason="话题规则已更改，讨论已终止。")
        elif self._state["status"] == "summarizing":
            self._summarize(self._closing_reason)
        elif self._closing_reason:
            self._state.update(status="error", error="授权或规则已变更，请重新生成纪要。")
        else:
            self._state.update(status="paused", reason="授权或规则已变更，旧申请已作废。")
        self._wake()

    def command(self, action, body):
        with self._cv:
            if self._closed:
                raise RetryTurn("会议已重置。")
            self._sync()
            self._expire()
            if action == "start":
                self._start(body)
                return
            state = self._state
            if action not in ("pause", "resume", "end", "say", "retry", "decide"):
                raise ValueError("未知会议操作。")
            if not state["id"] or body.get("id") != state["id"]:
                raise RetryTurn("会议已更换，请刷新后再试。")
            status = state["status"]
            if action == "pause" and status == "running":
                state.update(status="paused", speaker="", reason="主人暂停了讨论。")
            elif action == "resume" and status == "paused":
                self._advance()
            elif action == "retry" and status == "error":
                state.update(error="", reason=self._last_reason, status=self._failed_phase)
                self._due = self._clock()
            elif action == "end" and status in ("running", "paused", "waiting", "error"):
                self._expire(revoke=True)
                if (status == "error" and self._failed_phase == "summarizing") or not state["turn"]:
                    state.update(status="ended", reason="主人已结束本场讨论。", speaker="", error="")
                else:
                    self._summarize("主人提前结束了讨论。")
            elif action == "say" and status in ("running", "paused", "waiting"):
                self._intervene(body["text"])
            elif action == "decide":
                if type(body.get("approve")) is not bool or type(body.get("ticket")) is not str:
                    raise ValueError("请选择明确的审批结果。")
                ticket = next((t for t in state["tickets"] if t["id"] == body["ticket"]), None)
                if status != "waiting" or not ticket:
                    raise RetryTurn("这张审批卡已处理或失效。")
                self._resolve(ticket, body["approve"])
                if not state["tickets"]:
                    self._advance()
            else:
                raise RetryTurn("会议状态已变化，请刷新后重试。")
            self._wake()

    def _start(self, body):
        if self._state["status"] not in ("idle", "ended"):
            raise RetryTurn("请先结束当前讨论。")
        mode, limit = body["mode"], body.get("limit", 12)
        if mode not in ("duo", "group", "meeting") or type(limit) is not int or not 3 <= limit <= 12:
            raise ValueError("请选择有效模式，发言上限为 3 到 12 次。")
        partner = body.get("partner", "小橘")
        if mode == "duo" and partner not in ("小橘", "阿布"):
            raise ValueError("请选择一位对话伙伴。")
        agents = [a for a in delegates() if mode != "duo" or a.name in ("豚豚", partner)]
        if any(a.owner in self._policy["blocked"] for a in agents):
            raise ValueError("参会名单包含已拉黑的联系人，请调整名单或解除拉黑。")
        hidden = self._policy["hidden"] + tuple(v for a in agents for v in a.private)
        topic = input_text(body.get("topic"), self._policy, hidden)
        if not self.model.state(False)["enabled"]:
            raise DialogueError("请先配置 DeepSeek 并重启服务。")
        self._agents = agents
        self._state.update(id=secrets.token_urlsafe(12), mode=mode, topic=topic, status="running",
                           limit=limit, turn=0, speaker="", messages=[], tickets=[],
                           decisions=[], reason="", error="", summary="")
        self._votes = set()
        self._sources = [topic]
        self._seen = {k: set() for k in KINDS}
        self._closed_kinds = set()
        self._inserts = 0
        self._failed_phase = self._last_reason = self._closing_reason = ""
        self._due = self._clock()
        self._wake()
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="tuntun-meeting")
            self._thread.start()

    def _append(self, role, name, text):
        now = datetime.fromtimestamp(self._clock()).strftime("%H:%M:%S")
        self._state["messages"].append(dict(role=role, name=name, text=text, time=now))

    def _intervene(self, text):
        if self._inserts >= 12:
            raise ValueError("本场主人补充已达 12 次，请结束本场后重新讨论。")
        text = input_text(text, self._policy, self._hidden())
        self._inserts += 1
        self._append("owner", "主持人", text)
        self._votes.clear()
        self._state.update(speaker="")
        self._sources.append(text)
        # A new host proposal is never an approval. Retire outstanding cards
        # rather than transfer an earlier grant to changed terms.
        if self._state["tickets"]:
            self._expire(revoke=True)
        for kind in requests_for(text):
            self._seen[kind].clear()
            self._closed_kinds.discard(kind)
        if self._state["status"] == "waiting":
            self._advance()
        self._due = self._clock()

    def _resolve(self, ticket, approve):
        self._state["tickets"].remove(ticket)
        kind = ticket["kind"]
        if approve is None or not approve:
            status = "expired" if approve is None else "rejected"
            reason = "申请已失效" if approve is None else "申请已拒绝"
            text = f"本次{KIND_LABEL[kind]}{reason}，不执行。"
            self._closed_kinds.add(kind)
        else:
            status = "clarified" if ticket["clarify"] else "approved"
            text = ticket["preview"]
        self._state["decisions"].append(dict(kind=kind, status=status, text=text))
        self._append("system", "主人决定" if approve is not None else "系统", text)

    def _expire(self, *, revoke=False):
        state = self._state
        had_cards = bool(state["tickets"])
        for ticket in list(state["tickets"]):
            if revoke or ticket["expires"] <= self._clock():
                self._resolve(ticket, None)
        if had_cards and not revoke and not state["tickets"] and state["status"] == "waiting":
            self._advance()
            self._wake()

    def _ask(self, text, suggested):
        """Approval is scoped to this room/recipients and one exact preview."""
        state = self._state
        audience = "、".join(a.name for a in self._agents[1:])
        candidates = {}
        for source in self._sources + [text]:
            requested = requests_for(source, suggested if source == text else ())
            for kind in KINDS:
                if kind not in requested or kind in self._closed_kinds:
                    continue
                location = self._policy["location"]
                if kind == "location" and not location:
                    self._closed_kinds.add(kind)
                    self._append("system", "隐私保护", "实时位置已保密，本场不会分享。")
                    continue
                title, preview, clarify, key = describe(kind, source, location, audience)
                seen = self._seen[kind]
                if key in seen or (clarify and seen):
                    continue
                # If a concrete proposal arrived after a vague agenda, ask
                # about that exact proposal; never merge unrelated fragments.
                if kind not in candidates or (candidates[kind]["clarify"] and not clarify):
                    candidates[kind] = dict(kind=kind, detail=f"{title} · {source}",
                                            preview=preview, clarify=clarify, key=key)
        self._sources.clear()
        for kind in KINDS:
            if kind not in candidates:
                continue
            info = candidates[kind]
            self._seen[kind].add(info.pop("key"))
            state["tickets"].append(dict(info, id=secrets.token_urlsafe(16), expires=self._clock()+TTL))
        if state["tickets"]:
            self._votes.clear()
            state.update(status="waiting", speaker="", reason="请逐项决定，未批准前不会承诺。")

    def _advance(self):
        state = self._state
        if state["turn"] >= state["limit"]:
            self._summarize("已达到本场发言上限。")
        elif len(self._votes) == len(self._agents):
            self._summarize("所有代理均认为讨论可以收束。")
        else:
            state.update(status="running", speaker="", reason="", error="")
            self._due = self._clock() + self._interval

    def _summarize(self, reason):
        self._closing_reason = reason
        self._state.update(status="summarizing", speaker="", error="", reason=reason)
        self._due = self._clock()

    def _payload(self, speaker):
        s, hidden = self._state, self._hidden()
        # Re-filter at every call so a mid-session policy change also applies
        # to historical turns. Approved locations are not forwarded to the API.
        rows = [{"name": m["name"], "text": scrub(m["text"], hidden)} for m in s["messages"]
                if m["role"] in ("agent", "owner")]
        decisions = [dict(d, text="位置请求已处理，具体坐标不转发。" if d["kind"] == "location"
                          else scrub(d["text"], hidden)) for d in s["decisions"]]
        data = dict(topic=scrub(s["topic"], hidden), mode=s["mode"], participants=[a.name for a in self._agents],
                    history=rows, decisions=decisions, closed=sorted(self._closed_kinds),
                    turn=s["turn"]+int(speaker is not None), limit=s["limit"])
        if speaker is not None:
            data.update(speaker=speaker.speaker(), memory=[scrub(m, hidden) for m in speaker.memory],
                        votes=sorted(self._votes))
        return data

    def _job(self):
        # This loop and all mutators share the authorization lock. The external
        # inference below runs without that lock, with an invalidation stamp.
        while not self._closed:
            self._sync()
            self._expire()
            state = self._state
            if state["status"] == "waiting":
                until = min(t["expires"] for t in state["tickets"]) - self._clock()
                self._cv.wait(timeout=max(0.01, until))
                continue
            if state["status"] not in ("running", "summarizing"):
                self._cv.wait()
                continue
            if self._due > self._clock():
                self._cv.wait(timeout=max(0.01, self._due - self._clock()))
                continue
            agent = None
            if state["status"] == "running":
                agent = self._agents[state["turn"] % len(self._agents)]
                times = self._sent.setdefault(agent.name, deque())
                now, window = self._clock(), self._policy["window"]
                while times and times[0] <= now - window:
                    times.popleft()
                if len(times) >= self._policy["limit"]:
                    state.update(reason="已达发言频率上限，稍后自动继续。")
                    self._cv.wait(timeout=max(0.01, times[0] + window - now))
                    continue
                state.update(speaker=agent.name, reason="")
            return self._version, agent, self._payload(agent)

    def _commit(self, agent, result):
        state = self._state
        check_boundaries(result, self._closed_kinds)
        if agent is None:
            summary = check_generated(result, self._policy, self._hidden(), 480)
            state.update(summary=summary, status="ended", speaker="")
            return
        text = check_generated(result["text"], self._policy, self._hidden(), 180)
        labels, ready = result["requests"], result["ready"]
        if type(ready) is not bool or type(labels) is not list or any(k not in KINDS for k in labels):
            raise DialogueError("无效的发言。")
        self._sent[agent.name].append(self._clock())
        self._append("agent", agent.name, text)
        agent.memory.append(text)
        state["turn"] += 1
        if ready:
            self._votes.add(agent.name)
        else:
            self._votes.clear()
        self._ask(text, labels)
        if not state["tickets"]:
            self._advance()

    def _run(self):
        while True:
            with self._cv:
                job = self._job()
                if job is None:
                    return
                version, agent, payload = job
            try:
                result = (self.model.meeting_turn(payload) if agent is not None
                          else self.model.meeting_minutes(payload))
            except Exception:
                # Neither model output nor provider errors are copied to the UI.
                result = None
            with self._cv:
                self._sync()
                if self._closed or self._version != version:
                    continue
                try:
                    if result is None:
                        raise DialogueError("模型未返回有效内容。")
                    self._commit(agent, result)
                except (DialogueError, KeyError, TypeError, ValueError, AttributeError):
                    self._failed_phase = self._state["status"]
                    self._last_reason = self._state["reason"]
                    kind = "发言" if agent else "纪要"
                    self._state.update(status="error", speaker="", reason="",
                                       error=f"本次{kind}未生成或未通过校验。请重试，或结束本场。")
                self._wake()
