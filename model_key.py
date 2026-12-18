"""Only the current Windows user can use the local generic credential.
TUNTUN_API_KEY can also be supplied by the launching process."""
import os
import sys
import ctypes as c
from ctypes import wintypes as w
from getpass import getpass

TARGET = "Tuntun12/llm.markyin.com/kimi-k3.1-pro"


class _Cred(c.Structure):
    _fields_ = [("Flags", w.DWORD), ("Type", w.DWORD), ("TargetName", w.LPWSTR),
                ("Comment", w.LPWSTR), ("LastWritten", w.FILETIME),
                ("CredentialBlobSize", w.DWORD), ("CredentialBlob", c.c_void_p),
                ("Persist", w.DWORD), ("AttributeCount", w.DWORD),
                ("Attributes", c.c_void_p), ("TargetAlias", w.LPWSTR), ("UserName", w.LPWSTR)]


def read_key():
    if os.getenv("TUNTUN_API_KEY"):
        return os.environ["TUNTUN_API_KEY"].strip()
    if os.name != "nt":
        return ""
    api = c.WinDLL("advapi32", use_last_error=True)
    cred = c.POINTER(_Cred)()
    if not api.CredReadW(TARGET, 1, 0, c.byref(cred)):
        return ""
    try:
        item = cred.contents
        return c.string_at(item.CredentialBlob, item.CredentialBlobSize).decode("ascii").strip()
    finally:
        api.CredFree(cred)


def configure():
    if os.name != "nt":
        sys.exit("请通过运行环境提供 TUNTUN_API_KEY。")
    api = c.WinDLL("advapi32", use_last_error=True)
    if "--remove" in sys.argv:
        if not api.CredDeleteW(TARGET, 1, 0) and c.get_last_error() != 1168:
            sys.exit("未能移除本地凭据。")
        print("已移除本地凭据，请重启演示。")
        return
    key = getpass("API key (hidden): ").strip()
    if len(key) < 10 or not key.isascii() or not key.isprintable() or " " in key:
        sys.exit("密钥格式不正确。")
    buf = c.create_string_buffer(key.encode("ascii"))
    cred = _Cred(Type=1, TargetName=TARGET, CredentialBlobSize=len(key),
                 CredentialBlob=c.cast(buf,c.c_void_p), Persist=2, UserName="Tuntun12")
    if not api.CredWriteW(c.byref(cred), 0):
        sys.exit("保存失败，错误码：" + str(c.get_last_error()))
    print("凭据已写入当前用户的 Windows 凭据管理器。重启演示后生效。")


if __name__ == "__main__":
    configure()
