"""Build from a clean checkout with a Windows x64 Python + PyInstaller environment."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
ASSETS = ("index.html", "app.js", "app.css", "meeting.js", "meeting.css", "tuntun.svg")
SHOTS = ("00-guide", "01-authorization", "02-privacy", "03-approvals", "04-guest", "05-guard",
         "06-inbox", "07-privacy-assistant", "08-meeting", "09-approve", "10-minutes", "11-backend")
GUIDE = ("guide.html", "tuntun.svg") + tuple(f"screenshots/{name}.png" for name in SHOTS)
INTRO = """豚豚守护台  |  武汉市青年卡 · #12 主人授权和隐私边界

先完整解压。以下两种方式任选其一：
1. 看实拍：双击 guide.html，用方向键切换。无需联网、账号和密钥。
2. 亲自操作：双击 Tuntun.exe。若没有配置 DeepSeek 密钥：
   · 按回车，浏览并手动修改授权与防骚扰设置；
   · 或输入自备的 DeepSeek API 密钥后按回车，体验实时聊天、助手和会议。
   输入不回显，临时密钥不保存。模型服务按实际使用计费。

让浏览器自动打开主人端，保留启动窗口。点击「打开访客端」并排体验。
请在访客端试试：先垫20元，今晚七点在星湖书店见面，再发个定位。
回到主人端，点「待我确认」，只同意见面，拒绝另外两项。回访客端看结果。

全部资料均为虚构，请勿填写真实学生信息，不要转发主人链接。
换人体验：点「重置演示」。结束：启动窗口按 Ctrl+C，关闭两个页面。
源代码和文档：https://github.com/wangqianhui1314520-oss/Tuntun-SAIG12
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, help="新的输出目录")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        parser.error("请使用 Windows x64 Python。")
    for name in ASSETS + GUIDE:
        if not (ROOT / name).is_file():
            parser.error(f"缺少文件：{name}")
    target = args.output.resolve()
    target.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="Tuntun-build-") as tmp:
        cmd = [sys.executable, "-B", "-m", "PyInstaller", "--onefile", "--console", "--noupx",
               "--name", "Tuntun", "--distpath", tmp, "--workpath", str(Path(tmp) / "work"),
               "--specpath", tmp]
        for asset in ASSETS:
            cmd.extend(("--add-data", f"{ROOT / asset}:."))
        subprocess.run([*cmd, str(ROOT / "launcher.py")], cwd=ROOT, check=True)
        exe = Path(tmp) / "Tuntun.exe"
        subprocess.run([str(exe), "--check-install"], cwd=tmp, check=True, timeout=60)
        sums = []
        for name in ("Windows-x64", "Guide"):
            output = target / f"Tuntun-SAIG12-{name}.zip"
            with ZipFile(output, "x", ZIP_DEFLATED) as archive:
                if name == "Windows-x64":
                    archive.write(exe, "Tuntun.exe")
                    archive.writestr("START-HERE.txt", INTRO.replace("\n", "\r\n").encode("utf-8-sig"))
                for asset in GUIDE:
                    archive.write(ROOT / asset, asset)
            sums.append(sha256(output.read_bytes()).hexdigest() + "  " + output.name)
        (target / "SHA256SUMS.txt").write_bytes(("\n".join(sums) + "\n").encode("ascii"))
        print("\n".join(sums))


if __name__ == "__main__":
    main()
