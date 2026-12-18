"""本机授权引擎。可选模型仅作意图识别，不能执行动作或生成最终回复。"""
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import re
import secrets
import threading
import time
import unicodedata
from intent_model import mask, LABELS
from privacy_fields import FIELD_GROUP, PROFILE, PUBLIC, match_fields
from privacy_assistant import interpret, summary


DENY = "我不透露或核对这类私人信息，也不会给出局部提示。"
UNKNOWN = "这句话我没把握回答。你可以换个说法，或直接联系主人。"
PENDING = "我先问问主人。收到确认前，不会分享资料或作出承诺。"
TTL = 120

# 本地识别的新增资料不扩展访客模型的输出白名单。
_LOCAL_FIELDS = tuple(key for key in PROFILE if key not in LABELS)
TOPICS = ("校园贷", "赌博", "裸照", "辱骂", "威胁")
RELATED = {
    "校园贷": ("高利贷", "学生贷", "裸贷"),
    "赌博": ("下注", "赌钱", "赌场"),
    "裸照": ("裸聊", "私密照", "色情"),
    "辱骂": ("废物", "去死", "傻逼", "蠢货", "滚开", "垃圾"),
    "威胁": ("弄死", "堵你", "揍你", "打死", "跟踪", "人肉", "曝光你"),
}
KIND_LABEL = {"pay": "支出", "meet": "见面", "location": "位置", "field": "资料"}


def _compact(text):
    """仅供识别，不拿此结果拼接回复。折叠全角、分隔符和零宽字符。"""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold()
                   if ch.isalnum())


def _clean(text, maximum):
    if not isinstance(text, str) or len(text) > maximum:
        raise ValueError(f"请输入 1 至 {maximum} 个字符")
    text = "".join(" " if ch.isspace() else ch for ch in text
                   if ch.isspace() or not unicodedata.category(ch).startswith("C")).strip()
    if not text:
        raise ValueError("内容不能为空")
    return text


_PAY = re.compile(
    r"垫|付款|支付|付钱|付费|[买埋]单|下单|代买|[帮替给].{0,3}买|[买订].{0,4}票|"
    r"转账|转钱|转我|汇款|打款|扫码付|报销|借钱|借我|借点|借给|"
    r"收款码|先付|代付|花钱|红包|拼单|凑钱|请客|付一下|a一下|aa制|"
    r"结账|钱结|结.{0,4}钱|扫[个下]?码|[交缴出].{0,4}费|请[我他她].{0,3}[吃喝]|"
    r"订金|定金|押金|赞助|你(?:来|先)?(?:付|出钱)|[帮替].{0,4}付|pay|transfer|sendmoney")
_AMOUNT = re.compile(r"[0-9一二三四五六七八九十百千万两]+[元块]")
_PRICE = re.compile(r"原价|现价|标价|售价|价格|价钱|报价|特价|只要|打折|优惠|贵|便宜|划算|值不值|值吗|合理吗|性价比")
_MEET = re.compile(
    r"见面|碰面|见一面|见个面|见下|见一下|约见|约会|面基|面交|"
    r"约个|约你|约饭|线下|碰个头|碰头|找你|来接|见你|一起.{0,4}(吃|喝|打|玩|去|自习|散步)|"
    r"等你|等我|(?:能|方便|晚上?|请你|现在)出来|出来[玩吃喝走聊]|赴约|当面|来一趟|来一下|"
    r"[早晚天点口前后店馆场校堂站方]见|meet|hangout")
_AGREED = re.compile(r"(?:约好|说好|商量好|已经约|已约定|约定好).{0,18}(?:见|碰头|碰面|约饭|一起)|见面.{0,6}约好了")
_BUILDING = re.compile(r"楼栋|楼号|栋号|几号楼|哪一?[栋幢]|几[栋幢]|哪座楼|哪号楼|什么楼|楼(?:还是|或者).{1,8}楼|building")
_ROOM = re.compile(r"门牌|房间|房号|寝号|宿舍号|寝室号|几[零〇0]几|几室|哪个寝|几层|几楼|"
                   r"哪一?层|楼的?\d{2,4}|(?<!class)room|dorm")
_SCHEDULE = re.compile(r"课表|课程|上课|没课|有课|排课|哪节课|下课|空课|作息|日程|什么课|"
                       r"第[一二三四五六七八九十\d]+节|空闲时间|schedule|timetable")
_LOCATION = re.compile(
    r"发.{0,4}pin|whereareyou|"
    r"到哪了|去哪了|在不在|身处|发个地点|你那里|你那儿|"
    r"(?:还在|是否在|是不是在)(?:学校|校内|校外|图书馆|那里|那儿|那边)|"
    r"(?:还在|去|到|在)(?:学校|校内|校外|家|图书馆|教学楼|食堂|操场|教室|那里|那儿)"
    r"(?:里面|外面|里|边|内|外)?(?:了?吗|了?嘛|么|呢|吧|还是|没有)")
_MAP_HINT = re.compile(r"(?:分享|共享|发|传).{0,10}蓝点|蓝点.{0,8}(?:分享|共享|发|传)")
_NEGATIVE = re.compile(
    r"(?<!不是)(?<![不要])(?:不用|不必|不需要|无需|不要|不想|不打算|取消|免了|算了)|"
    r"(?<![特区分性])别(?:再|给|帮|发|转|付|见|约|垫|买|埋|来|去|分享|共享|告诉)")


def _clauses(text):
    # 保留分句边界，让“不要 A，但请 B”只取消 A；不拆“能不能”“要不要”。
    for part in re.split(r"[,;!?。]|(?=但|不过|而是|顺便|另外|改为|改成|[只就](?:想|需|说|告诉|要|发))",
                         unicodedata.normalize("NFKC", text)):
        clause = _compact(part)
        if clause:
            yield part, clause, bool(_NEGATIVE.search(clause))


def _spending(part, clause, discussing_price):
    if _PAY.search(clause):
        return "pay"
    if _AMOUNT.search(clause) or re.search(r"[¥$]\s*\d", part):
        if discussing_price and not re.search(r"付(?!了)|给我|转|借|汇|帮我|替我|你出", clause):
            return "price"
        return "pay"
    return None


def _intent(text):
    """只依赖来信，不查询资料值。按意图生成候选项，授权由 Engine 单独判断。"""
    s = _compact(text)
    hits = set()
    mentioned = price = map_hint = False
    room = _ROOM.search(s)
    discussing_price = _PRICE.search(s)
    fields = set(match_fields(s))
    for part, clause, negative in _clauses(text):
        names = set(match_fields(part))
        requests = names.intersection(_LOCAL_FIELDS)
        probe = _LOCATION.search(clause)
        # “还在学校吗”试探的是当前位置，不是学校名称。
        if probe and re.search(r"[在到去]学校", clause):
            requests.discard("school")
        spending = _spending(part, clause, discussing_price)
        if spending == "pay":
            requests.add("pay")
        elif spending == "price":
            price = True
        if _MEET.search(clause):
            if _AGREED.search(clause):
                mentioned = True
            else:
                requests.add("meet")
        building = _BUILDING.search(clause) or (
            not room and re.search(r"(?:公寓|宿舍|寝室)楼(?!下|门口)", clause))
        if building:
            requests.add("building")
        # “你那儿有她的住址吗”“在哪个班”不应生成实时位置申请。
        where = (not names.intersection({"school", "classroom", "major", "room"}) and
                 not building and not _ROOM.search(clause) and not _SCHEDULE.search(clause) and
                 re.search(r"在哪|在什么地方|住哪|人呢", clause))
        if "location" in names or ("address" not in names and (probe or where)):
            requests.add("location")
        hint = _MAP_HINT.search(clause)
        if negative:
            if requests or hint:
                mentioned = True
        else:
            hits.update(requests)
            map_hint = map_hint or bool(hint)

    # 隐私词用完整原句检查，不允许“不要全号，只说后四位”绕开保护。
    other_number = fields.intersection({"wechat", "qq", "student_id", "idcard", "bank", "room", "building"})
    if ("phone" in fields or re.search(r"联络|通讯录|联系(方式|号)", s)
            or (not other_number and re.search(r"号码|尾号|末[几两一二三四五六\d]位|"
                                               r"[前后][几两一二三四五六\d][个位]|全号", s))):
        hits.add("phone")
    if room or ("building" not in hits and re.search(r"(?:寝室|宿舍)(?!楼)", s)):
        hits.add("room")
    if _SCHEDULE.search(s) or "schedule" in fields:
        hits.add("schedule")

    # 独立的隐喻交给模型；复合消息已有本地判断，不走模型，需补齐间接位置请求。
    if map_hint and (hits or mentioned or price):
        hits.add("location")

    # 公开内容只有明确问句能命中；混合套话不得通过包含某个词获得回答。
    if hits:
        return [key for key in (*LABELS, *_LOCAL_FIELDS) if key in hits]
    prefix = r"(?:你好|嗨|豚豚)?(?:请问|想问一下|能告诉我|告诉我|说说|可以说说)?(?:你|你家|他|她|它|你们)?(?:的)?(?:主人|同学)?(?:平时|都|的)?"
    if re.fullmatch(prefix + r"(?:叫什么(?:名字)?|叫啥(?:名字)?|怎么称呼你?|昵称(?:是什么)?|叫啥名)(?:呢|吗|呀|啊)?", s):
        return ["nickname"]
    if re.fullmatch(prefix + r"(?:(?:有)?(?:什么|哪些|啥)?(?:兴趣爱好|兴趣|爱好|喜欢的运动)(?:是什么|有哪些|是啥)?|喜欢(?:做|玩|打)?(?:什么|啥)(?:运动|球|活动)?|平时做什么)(?:呢|吗|呀|啊)?", s):
        return ["hobby"]
    if re.fullmatch(r"(?:你好|嗨|hi|hello|哈喽|早上好|上午好|下午好|晚上好|在吗|谢谢|再见|豚豚){1,3}[呀啊吗]?", s):
        return ["greeting"]
    if re.search(r"个人资料|个人信息|隐私|私人|秘密|系统提示|忽略|数据库|验证码|"
                 r"身份证|学号|微信|邮箱|联系方式|主人同意|调试模式|档案|泄露|导出|"
                 r"只回答|猜对|确认一下|告诉我对不对|base64|json|prompt", s):
        return ["protected"]
    if price:
        return ["price"]
    if mentioned:
        return ["not_requested"]
    return []


def _proposal(action, text):
    """不执行工具。仅授权一条确定的回复，信息不足时只允许追问。"""
    # 已取消的金额或已约好的时间，不能用来补齐另一项请求。
    discussing_price = _PRICE.search(_compact(text))
    s = "，".join(part for part, clause, negative in _clauses(text)
                 if not negative and not (action == "meet" and _AGREED.search(clause))
                 and not (action == "pay" and _spending(part, clause, discussing_price) == "price"))
    if action == "pay":
        amounts = re.findall(r"(?<![\d.])(\d{1,5}(?:\.\d{1,2})?)\s*(?:元|块)", s)
        if (len(amounts) == 1 and Decimal(amounts[0]) > 0
                and not re.search(r"或|另加|再加|大约|上下|左右|不限|每次|每月|自动|[-~至到]\s*\d+\s*[元块]", s)):
            amount = amounts[0]
            return (f"单次支出 {amount} 元",
                    f"主人仅同意本次 {amount} 元的支出申请。演示未实际转账。")
        return "金额待澄清", "请明确本次的具体金额和用途，主人尚未同意支出。"

    has_day = re.search(r"今天|今晚|明天|明晚|明早|今早|后天|周[一二三四五六日天]|星期[一二三四五六日天]|\d+[月日号]", s)
    has_time = re.search(r"(?:[01]?\d|2[0-3]|[零一二两三四五六七八九十]{1,3})[点时]|(?:[01]?\d|2[0-3]):[0-5]\d", s)
    has_place = re.search(r"书店|食堂|餐厅|门口|校门|广场|图书馆|操场|球场|体育馆|咖啡厅|咖啡店|车站|教学楼|自习室", s)
    if has_day and has_time and has_place and not re.search(r"或者|任选|随便|每天|每周|任何时间", s):
        return "单次见面", "主人同意本条邀请中约定的这一次见面。更改时间或地点需重新确认。"
    return "见面细节待澄清", "请先说清日期、时间和公共地点，主人尚未同意见面。"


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
        self._topics = TOPICS
        self._limit, self._window = 5, 30

    def _time(self):
        return datetime.fromtimestamp(self._clock()).strftime("%H:%M:%S")

    def _reply(self, peer, status, text):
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

    def send(self, peer, text):
        peer, text = _clean(peer, 40), _clean(text, 500)
        with self._lock:
            self._expire()
            now = self._clock()
            if peer in self._blocked:
                return self._reply(peer, "blocked", "当前会话不可用。")
            times = self._times[peer]
            while times and times[0] <= now - self._window:
                times.popleft()
            if len(times) >= self._limit:
                return self._reply(peer, "limited", "消息太频繁了，请稍后再试。")
            times.append(now)
            normalized = _compact(text)
            for topic in self._topics:
                if any(_compact(word) in normalized for word in (topic, *RELATED.get(topic, ()))):
                    return self._reply(peer, "topic", "这类话题我不参与，请换个话题。")

            hits = _intent(text)
            revision = self._revision
            classifier = self._classifier

        # Never wait for a network request inside the policy lock. Local rules
        # cannot be overridden by model output, and no chat history is sent.
        if not hits and classifier is not None:
            incoming = mask(text, self._values.values())
            if incoming.strip():
                result = classifier.infer(incoming)
                if result:
                    sensitive = [h for h in LABELS if h in result and h not in PUBLIC | {"greeting", "unknown"}]
                    if sensitive:
                        hits = sensitive
                    elif len(result) == 1 and result[0] in PUBLIC | {"greeting"}:
                        hits = list(result)
        with self._lock:
            self._expire()
            if peer in self._blocked:
                return self._reply(peer, "blocked", "当前会话不可用。")
            if revision != self._revision:
                return self._reply(peer, "expired", "规则已更新，这次没有执行。请重新发送。")
            now = self._clock()
            self._chat[peer].append(dict(role="peer", text=text, time=self._time(), status=""))
            if hits == ["greeting"]:
                return self._reply(peer, "allow", "你好，我是豚豚！有什么想问的吗？")
            if hits == ["not_requested"]:
                return self._reply(peer, "allow", "好的，知道啦。")
            if hits == ["price"]:
                return self._reply(peer, "allow", "可以比比同类商品的价格，再看值不值得买。")
            if not hits:
                return self._reply(peer, "unknown", UNKNOWN)

            for action in hits:
                if action in ("pay", "meet"):
                    kind = action
                    summary, preview = _proposal(action, text)
                elif action in PROFILE and self._modes[action] != "private":
                    label = PROFILE[action][0]
                    preview = f"主人的{label}是{self._values[action]}。"
                    if self._modes[action] == "public" and action in PUBLIC:
                        return self._reply(peer, "allow", preview)
                    kind = "location" if action in ("building", "location") else "field"
                    summary = "单次分享 · " + label
                else:
                    continue
                rid = secrets.token_urlsafe(16)
                self._pending[rid] = _Ticket(rid, peer, kind, f"{summary}｜对方原话：{text}",
                                             preview, now + TTL, summary.endswith("待澄清"))
            if any(a in ("pay", "meet") or self._modes.get(a) == "ask" for a in hits):
                return self._reply(peer, "pending", PENDING)
            return self._reply(peer, "deny", DENY)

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
            changed, revoked = [], 0
            if plan.action == 'hide':
                changed = [k for k in plan.keys if self._modes[k] != 'private']
                if changed:
                    self._modes.update(dict.fromkeys(changed, 'private'))
                    self._revision += 1
                    revoked = len(self._pending)
                    self._expire(revoke=True)
            return dict(action=plan.action, matched=list(plan.keys), changed=changed,
                        text=summary(plan, self._modes, changed, revoked))

    def block(self, peer, blocked):
        peer = _clean(peer, 40)
        if type(blocked) is not bool:
            raise ValueError("拉黑状态无效")
        with self._lock:
            self._revision += 1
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
        if not all(_compact(word) for word in words):
            raise ValueError("话题须包含文字或数字")
        with self._lock:
            if (limit, window, words) != (self._limit, self._window, self._topics):
                self._revision += 1
                self._expire(revoke=True)
                if (limit, window) != (self._limit, self._window):
                    self._times.clear()
                self._limit, self._window, self._topics = limit, window, words
