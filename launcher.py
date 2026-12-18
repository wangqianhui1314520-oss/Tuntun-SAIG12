"""Contest entry point. Temporary input stays in this process, never in files or URLs."""
from __future__ import annotations

import getpass
import json
import sys
from threading import Thread
from urllib.request import ProxyHandler, Request, build_opener

import server
from model_key import read_key


def choose_key():
    configured = read_key()
    if configured or not sys.stdin or not sys.stdin.isatty():
        return configured
    print("\n豚豚守护台  |  #12 主人授权和隐私边界\n"
          "  直接按回车：浏览界面，手动调整授权与防骚扰设置。\n"
          "  体验实时对话：输入自己的 DeepSeek API 密钥后按回车。\n"
          "  输入不回显，仅本次有效。联网调用按服务商规则计费。\n"
          "  不用密钥看完整流程：双击解压目录里的 guide.html。\n", flush=True)
    while True:
        try:
            key = getpass.getpass("DeepSeek API Key（可留空）: ").strip()
        except EOFError:
            return ""
        if not key or (10 <= len(key) <= 512 and key.isascii() and key.isprintable() and " " not in key):
            return key
        print("格式不对，请重新输入，或按回车跳过。", flush=True)


def check_install():
    """Exercise the actual bundled server and its static resources on loopback."""
    client = build_opener(ProxyHandler({}))
    with server.Demo(0) as demo:
        thread = Thread(target=demo.serve_forever, daemon=True)
        thread.start()
        try:
            def fetch(path, owner=False):
                headers = {"Authorization": "Bearer " + demo.owner_key} if owner else {}
                with client.open(Request(demo.origin + path, headers=headers), timeout=5) as r:
                    return r.read()

            for path, (name, _) in server.FILES.items():
                content = fetch(path)
                if not content or content != (server.ROOT / name).read_bytes():
                    raise RuntimeError("Bundled resource error: " + name)
            guest = json.loads(fetch("/api/state"))
            owner = json.loads(fetch("/api/state", True))
            if (guest["owner"] or not owner["owner"] or guest["ai"]["enabled"]
                    or "room" in guest or "room" not in owner
                    or not set(guest) <= {"chat", "peer", "owner", "ai"}):
                raise RuntimeError("Invalid initial session")
            print(f"OK assets={len(server.FILES)} owner=1 guest=1 model=off")
        finally:
            demo.shutdown()
            thread.join(timeout=5)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check-install"]:
        check_install()
    else:
        try:
            server.main(choose_key)
        except KeyboardInterrupt:
            pass
