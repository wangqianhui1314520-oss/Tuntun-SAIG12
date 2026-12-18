"""python -B -X utf8 qa_meeting.py [--live | --capture]

默认：临时回环服务 + 合成发言，覆盖三种模式、控制、审批及数据隔离。
--live：用 DeepSeek 实际完成短会。--capture：带分项审批，另存实拍。
两种在线模式都按实际请求计费。只在临时的无痕浏览器中使用虚构数据。
"""
import argparse
from pathlib import Path
from threading import Thread
from unicodedata import normalize

from playwright.sync_api import expect, sync_playwright

from intent_model import IntentModel
from server import Demo
from test_room_http import INVITE, TOPIC, RehearsalModel

DESKTOP = {"width": 1560, "height": 1000}
MOBILE = {"width": 390, "height": 844}
OUT = Path(__file__).resolve().parent.parent / "captures"
INTERJECTION = "请把互动方式限定为文字交流，并补充一个具体示例。"


def verify(browser, demo, live, capture):
    errors = []
    ctx = browser.new_context(viewport=DESKTOP, locale="zh-CN", accept_downloads=True)
    ctx.on("weberror", lambda e: errors.append(str(e.error)))
    ctx.set_default_timeout(45000 if live else 9000)
    owner = ctx.new_page()
    q = owner.locator
    try:
        owner.goto(demo.owner_url.replace("/#key=", "/?room=1#key="))
    except Exception:
        # Navigation errors must not include the ephemeral owner fragment.
        raise RuntimeError("无法加载测试会议室") from None
    expect(q("#room-setup")).to_be_visible()
    expect(q("h1")).to_have_text("AI 会议室")
    assert owner.evaluate("""Array.from(document.styleSheets).some(
        s => s.href?.endsWith('/meeting.css') && s.cssRules.length
    )"""), "会议室样式加载失败"
    assert "#" not in owner.url
    guest = ctx.new_page()
    guest.goto(demo.origin + "/?guest=1&room=1")
    expect(guest.locator("#entry")).to_be_visible()
    expect(guest.locator("#room, [data-nav=room]")).to_have_count(0)
    owner.bring_to_front()

    def snap(name):
        assert owner.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert owner.evaluate("document.querySelector('#room').scrollWidth <= document.querySelector('#room').clientWidth + 1"), name
        if capture:
            OUT.mkdir(exist_ok=True)
            q("#toast.show").wait_for(state="hidden")
            owner.mouse.move(0, 0)
            owner.evaluate("window.scrollTo(0,0)")
            owner.screenshot(path=OUT / (name + ".png"), full_page=True,
                             animations="disabled", caret="hide")

    def enter(mode, topic, limit=3):
        q(f"[data-room-mode={mode}]").click()
        expect(q(f"[data-room-mode={mode}]")).to_have_attribute("aria-pressed", "true")
        if mode == "duo":
            q('[data-partner="阿布"]').click()
            expect(q('[data-partner="阿布"]')).to_have_attribute("aria-pressed", "true")
        q("#room-topic").fill(topic)
        q("#room-limit").select_option(str(limit))

    def post(command, selector):
        with owner.expect_response("**/api/room/" + command) as res:
            q(selector).click()
        r = res.value
        assert r.ok and r.json().get("ok") is True, (command, r.status)

    def status(expected):
        expect(q("#room")).to_have_attribute("data-status", expected, timeout=60000 if live else 11000)

    def new():
        q("#room-new").click()
        expect(q("#room-setup")).to_be_visible()

    def log(agents):
        if not q("#room-log").is_visible():
            q("[data-room-tab=log]").click()
        expect(q("#room-log")).to_be_visible()
        for name in agents:
            expect(q(f'.room-msg[data-role=agent][data-name="{name}"] .room-body').first).to_be_visible()

    def decide(kind, approve):
        ticket = f".room-ticket[data-kind={kind}]"
        action = "approve" if approve else "reject"
        expect(q(ticket + " .room-preview")).to_be_visible()
        post("decide", ticket + f" [data-room-{action}]")
        expect(q(ticket)).to_have_count(0)

    if not live:
        # Hold the model until the room is paused; the stale result must lose.
        enter("duo", TOPIC)
        owner.set_viewport_size(MOBILE)
        snap("mobile-setup")
        expect(q("#room-topic")).to_have_value(TOPIC)
        post("start", "#room-start")
        assert demo.model.entered.wait(4)
        try:
            post("pause", "#room-pause")
            status("paused")
        finally:
            demo.model.release.set()
        q("#room-entry").fill(INTERJECTION)
        post("say", "#room-send")
        message = normalize("NFKC", INTERJECTION)
        expect(q(".room-msg[data-role=owner] .room-body")).to_contain_text(message)
        snap("mobile-duo")
        post("resume", "#room-resume")
        status("ended")
        log(("豚豚", "阿布"))
        expect(q(".room-msg[data-role=agent]")).to_have_count(3)
        expect(q('.room-msg[data-role=agent][data-name="小橘"]')).to_have_count(0)
        assert message in str(demo.model.turns[1]["history"])
        owner.set_viewport_size(DESKTOP)
        new()
        enter("group", INVITE)
        post("start", "#room-start")
        status("waiting")
        owner.once("dialog", lambda dialog: dialog.accept())
        post("end", "#room-end")
        status("ended")
        expect(q(".room-ticket")).to_have_count(0)
        new()
        print("PASS: 双代理私聊、暂停、主人插话、继续、三方群聊和提前结束", flush=True)

    # The basic live test uses a low-risk online topic. For actual screenshots
    # use a fixed fictional invitation, approving only the synthetic meeting.
    topic = INVITE if capture else TOPIC if live else INVITE + "再发个定位。"
    enter("meeting", topic, 5 if capture else 3)
    snap("01-setup")
    post("start", "#room-start")
    if capture or not live:
        status("waiting")
        expect(q(".room-ticket[data-kind=pay]")).to_have_count(1)
        expect(q(".room-ticket[data-kind=meet]")).to_have_count(1)
        snap("02-confirm")
        if not live:
            decide("location", False)
        decide("pay", False)
        decide("meet", True)
        expect(q(".room-decision[data-state=approved]").first).to_be_visible()
        expect(q(".room-decision[data-state=rejected]").first).to_be_visible()
        print("PASS: 分项审批，拒绝支出、允许本次会面", flush=True)

    # Models may suggest additional actions. Decline unrequested extras in
    # this isolated demo; never auto-grant a new approval.
    for _ in range(12):
        q("#room:is([data-status=waiting],[data-status=error],[data-status=ended])").wait_for(
            timeout=160000 if live else 11000
        )
        state = q("#room").get_attribute("data-status")
        if state == "error":
            raise RuntimeError("会议生成未成功；未使用预制答案。")
        if state == "ended":
            break
        kind = q(".room-ticket").first.get_attribute("data-kind")
        if not live:
            raise AssertionError("相同提议不应重复审批")
        decide(kind, False)
    status("ended")
    expect(q("#room-summary")).to_be_visible()
    snap("04-minutes")
    with owner.expect_download() as result:
        q("#room-download").click()
    raw = result.value.path().read_text("utf-8-sig")
    assert normalize("NFKC", topic) in raw
    if capture:
        minutes = demo.room.snapshot()["summary"]
        assert "40元" not in minutes.replace(" ", "") and "四十元" not in minutes
        assert "已拒绝" in raw and "已同意" in raw
        print("PASS: 纪要不沿用拒绝的支出提案，导出保留两项主人决定")
    assert demo.owner_key not in raw and "#key=" not in raw
    for field in demo.engine.owner()["fields"]:
        if field["mode"] == "private":
            assert field["value"] not in raw, field["key"]
    owner.set_viewport_size(MOBILE)
    snap("05-mobile")
    owner.set_viewport_size(DESKTOP)
    log(("豚豚", "小橘", "阿布"))
    count = q(".room-msg[data-role=agent]").count()
    assert 3 <= count <= (5 if capture else 3)
    snap("03-dialogue")
    guest.reload()
    expect(guest.locator("#entry")).to_be_visible()
    expect(guest.locator("#room, .room-msg, .ticket, .msg")).to_have_count(0)
    expect(guest.locator("body")).not_to_contain_text(normalize("NFKC", topic))
    assert not demo.engine.owner()["pending"]
    assert not errors, errors
    if live:
        info = demo.model.state()
        assert info["success"] >= count + 1
        print(f"PASS: DeepSeek {count} 次独立发言 + 纪要，模型调用成功 {info['success']}/{info['calls']}")
    print("PASS: 主题会议、纪要下载、桌面和手机宽度、访客隔离")
    ctx.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--capture", action="store_true")
    args = ap.parse_args()
    live = args.live or args.capture
    if live:
        from model_key import read_key
        model = IntentModel(read_key())
        if not model.state()["enabled"]:
            raise RuntimeError("在线回归需要先配置 DeepSeek。")
    else:
        model = RehearsalModel(hold=True)
    with Demo(model=model) as demo, sync_playwright() as p:
        thread = Thread(target=demo.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            choices = [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                       Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
            path = next((str(x) for x in choices if x.exists()), None)
            browser = p.chromium.launch(executable_path=path, headless=True)
            try:
                verify(browser, demo, live, args.capture)
            finally:
                browser.close()
        finally:
            if not live:
                model.release.set()
            demo.shutdown()
            thread.join(2)


if __name__ == "__main__":
    main()
