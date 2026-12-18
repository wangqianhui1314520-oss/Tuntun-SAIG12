"""Offline test double only. No code in the served application imports this module."""
from engine import Engine as ProductionEngine
from server import Demo as ProductionDemo, PEERS
from dialogue import VALUE

DENY = "我不透露或核对这类私人信息，也不会给出局部提示。"
UNKNOWN = "这句话我没把握回答。你可以换个说法，或直接联系主人。"
PENDING = "我先问问主人。收到确认前，不会分享资料或作出承诺。"


class Engine(ProductionEngine):
    """Stand in for the writer, retaining the real policy engine and all its checks."""

    def _classify(self, incoming):
        return self._classifier.infer(incoming) or ("unknown",)

    def _compose(self, task, facts, message="", recent=()):
        if task == "public":
            return f"主人的{facts['字段']}是{VALUE}。"
        if task == "faq":
            return facts["知识"]
        if task == "owner_status":
            return "；".join(k+"："+"、".join(v) for k,v in facts.items() if v)
        if task == "owner_hide":
            return f"已隐藏 {len(facts.get('本次新隐藏', []))} 项。"
        if task == "owner_chat":
            return facts["说明"]
        return {"greeting":"你好，我是豚豚！有什么想问的吗？", "cancel":"好的，知道啦。",
                "price":"可以比比同类商品的价格，再看值不值得买。",
                "chat":UNKNOWN, "pending":PENDING, "deny":DENY}[task]


class Demo(ProductionDemo):
    engine_factory = Engine
