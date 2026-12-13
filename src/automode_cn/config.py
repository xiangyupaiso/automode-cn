"""Configuration, secret storage, and CC Switch reconciliation."""

import base64
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path

DEFAULT_DIR = Path.home() / ".automode-cn"
DEFAULT_CONFIG = DEFAULT_DIR / "config.json"
SETTINGS = Path.home() / ".claude" / "settings.json"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, decrypt: bool = False) -> bytes:
    if os.name != "nt":
        raise OSError("DPAPI is only available on Windows")
    source = DATA_BLOB(len(data), ctypes.cast(ctypes.create_string_buffer(data), ctypes.POINTER(ctypes.c_char)))
    target = DATA_BLOB()
    function = ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    function.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p, ctypes.c_void_p,
                         ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree.restype = ctypes.c_void_p
        ctypes.windll.kernel32.LocalFree(ctypes.cast(target.pbData, ctypes.c_void_p))


def protect_secret(text: str) -> str:
    raw = text.encode("utf-8")
    if os.name == "nt":
        return "dpapi:" + base64.b64encode(_dpapi(raw)).decode("ascii")
    return "plain:" + base64.b64encode(raw).decode("ascii")


def recover_secret(blob: str) -> str:
    if blob.startswith("dpapi:"):
        return _dpapi(base64.b64decode(blob[6:]), decrypt=True).decode("utf-8")
    if blob.startswith("plain:"):
        return base64.b64decode(blob[6:]).decode("utf-8")
    raise ValueError("unsupported secret encoding")


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_config(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(temporary, path)
    if os.name == "nt":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def load_settings(path: Path = SETTINGS) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_settings(path: Path, data: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(temporary, path)


def reconcile_settings(settings: dict, config: dict) -> tuple[dict, bool]:
    """Adopt a new external upstream and restore only router-owned fields."""
    env = settings.setdefault("env", {})
    if not isinstance(env, dict):
        env = {}
        settings["env"] = env
    changed = False
    current = env.get("ANTHROPIC_BASE_URL")
    router_url = config.get("router_url", "http://127.0.0.1:15722")
    if current and current != router_url:
        config["upstream"] = current
        changed = True
    if env.get("ANTHROPIC_BASE_URL") != router_url:
        env["ANTHROPIC_BASE_URL"] = router_url
        changed = True
    if env.get("CLAUDE_CODE_AUTO_MODE_SERVER") != "0":
        env["CLAUDE_CODE_AUTO_MODE_SERVER"] = "0"
        changed = True
    return settings, changed
