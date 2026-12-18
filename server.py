"""豚豚 · 本机演示服务。Python 3.10+，运行仅依赖标准库。"""
from __future__ import annotations

import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit, parse_qs
import webbrowser

from engine import Engine
from dialogue import DialogueError, RetryTurn
from intent_model import IntentModel
from model_key import read_key
from meeting import MeetingRoom

ROOT = Path(__file__).resolve().parent
FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
         "/meeting.js": ("meeting.js", "text/javascript"), "/meeting.css": ("meeting.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/tuntun.svg": ("tuntun.svg", "image/svg+xml")}
PEERS = ("小禾", "阿屿")


class Demo(ThreadingHTTPServer):
    daemon_threads = True
    engine_factory = Engine

    def __init__(self, port=0, model=None):
        self.owner_key = secrets.token_urlsafe(32)
        self.model = model if model is not None else IntentModel()
        self.engine = self.engine_factory(classifier=self.model)
        self.room = MeetingRoom(self.engine, self.model)
        self.lock = threading.RLock()
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"

    @property
    def owner_url(self):
        return self.origin + "/#key=" + self.owner_key

    def server_close(self):
        self.room.close()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    server: Demo

    def log_message(self, *args):
        pass

    def reply(self, data, status=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(data)

    def fail(self, msg, status=400):
        self.reply({"error": msg}, status)

    def authorized_request(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.fail("请从启动窗口打开此演示。", 403)
            return False
        if self.headers.get("Origin", self.server.origin) != self.server.origin:
            self.fail("仅支持本机同源操作。", 403)
            return False
        auth = self.headers.get("Authorization", "")
        self.owner = hmac.compare_digest(auth.encode(), ("Bearer " + self.server.owner_key).encode())
        if auth and not self.owner:
            self.fail("主人会话已失效，请从启动窗口重新进入。", 401)
            return False
        return True

    def peer(self, requested):
        if requested not in PEERS or (not self.owner and requested != PEERS[0]):
            raise ValueError("当前窗口无此联系人权限。")
        return requested

    def do_GET(self):
        if not self.authorized_request():
            return
        uri = urlsplit(self.path)
        if uri.path in FILES:
            file, mime = FILES[uri.path]
            return self.reply((ROOT / file).read_bytes(), mime=mime)
        if uri.path == "/api/state":
            try:
                peer = self.peer(parse_qs(uri.query).get("peer", [PEERS[0]])[0])
                with self.server.lock:
                    e = self.server.engine
                    state = e.owner() if self.owner else {}
                    if self.owner:
                        state["room"] = self.server.room.snapshot()
                    state["chat"] = e.chat(peer)
                    state["peer"] = peer
                    state["owner"] = self.owner
                    state["ai"] = {"enabled": self.server.model.state(False)["enabled"]}
                    return self.reply(state)
            except ValueError as err:
                return self.fail(str(err))
        self.fail("页面不存在。", 404)

    def do_POST(self):
        if not self.authorized_request():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 8192:
                return self.fail("请求过长或为空。", 413)
            # Consume the bounded payload before closing a rejected POST. On
            # Windows, closing with unread bytes can reset a valid 403 response.
            payload = self.rfile.read(length)
            if self.path != "/api/send" and not self.owner:
                return self.fail("操作仅限主人。", 403)
            if self.headers.get_content_type() != "application/json":
                return self.fail("请使用 JSON。", 415)
            body = json.loads(payload.decode("utf-8"))
            if type(body) is not dict:
                return self.fail("请求格式有误。")
            def get(k, t=str):
                v = body[k]
                if type(v) is not t:
                    raise ValueError("参数格式有误。")
                if t is str:
                    v.encode("utf-8")
                return v
            if self.path == "/api/privacy":
                # The owner gate above also covers this route. No server lock
                # during model inference: other visitors can still be served.
                e = self.server.engine
                result = e.privacy(get("text"), body.get("context", []))
                if self.server.engine is not e:
                    return self.fail("演示已重置，请重新发出设置指令。", 409)
                self.server.room.sync_policy()
                return self.reply(result)
            if self.path == "/api/send":
                msg = get("text").strip()
                if not msg or len(msg) > 300:
                    return self.fail("请发送 1–300 字的消息。")
                e = self.server.engine
                result = e.send(self.peer(get("peer")), msg)
                if self.server.engine is not e:
                    return self.fail("演示已重置，请重新提问。", 409)
                return self.reply(result)
            with self.server.lock:
                e = self.server.engine
                result = {"ok": True}
                if self.path.startswith("/api/room/"):
                    self.server.room.command(self.path[len("/api/room/"):], body)
                elif self.path == "/api/mode":
                    e.set_mode(get("key"), get("mode"))
                elif self.path == "/api/decide":
                    e.decide(get("id"), get("approve", bool))
                elif self.path == "/api/block":
                    e.block(self.peer(get("peer")), get("blocked", bool))
                elif self.path == "/api/configure":
                    topics = get("topics", list)
                    if not all(isinstance(t, str) for t in topics):
                        raise ValueError("请填写话题名称。")
                    for t in topics:
                        t.encode("utf-8")
                    e.configure(get("limit", int), get("window", int), topics)
                elif self.path == "/api/reset":
                    self.server.room.close()
                    self.server.engine = self.server.engine_factory(classifier=self.server.model)
                    self.server.room = MeetingRoom(self.server.engine, self.server.model)
                else:
                    return self.fail("接口不存在。", 404)
                self.server.room.sync_policy()
                self.reply(result)
        except DialogueError as err:
            self.fail(str(err), 503)
        except RetryTurn as err:
            self.fail(str(err), 409)
        except (KeyError, TypeError, UnicodeError, json.JSONDecodeError, RecursionError):
            self.fail("参数不正确。")
        except ValueError as err:
            self.fail(str(err))


def main(key_loader=read_key):
    parser = argparse.ArgumentParser(description="豚豚 · 主人授权和隐私边界")
    parser.add_argument("--port", type=int, help="默认 8120，被占用则自动选择空闲端口")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--room", action="store_true", help="直接打开 AI 会议室")
    parser.add_argument("--preview", action="store_true", help="跳过密钥读取，仅浏览界面和手动设置")
    args = parser.parse_args()
    model = IntentModel("" if args.preview else key_loader())
    if not model.state(False)["enabled"]:
        print("当前未启用实时对话。可打开 guide.html 看实拍，或重新启动并配置密钥。")
    # Reuse the browser origin across launches so an owner sees the tour once.
    try:
        instance = Demo(8120 if args.port is None else args.port, model)
    except OSError as exc:
        import errno
        if args.port is not None or exc.errno not in (errno.EADDRINUSE, 10048):
            raise
        instance = Demo(0, model)
    with instance as server:
        print("豚豚 | 虚构数据 · 本机演示\n请保留本窗口，按 Ctrl+C 结束。\n"
              f"主人专用（勿转发）：{server.owner_url}\n"
              f"访客入口：{server.origin}/?guest=1", flush=True)
        if not args.no_browser:
            dest = server.owner_url
            if args.room:
                dest = dest.replace("/#key=", "/?room=1#key=")
            webbrowser.open(dest)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
