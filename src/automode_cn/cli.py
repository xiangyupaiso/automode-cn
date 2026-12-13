"""Command-line installation and lifecycle management."""

import argparse
import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import winreg
from datetime import datetime
from pathlib import Path

from .config import (DEFAULT_CONFIG, DEFAULT_DIR, SETTINGS, load_config, load_settings,
                     protect_secret, reconcile_settings, save_config, save_settings)
from .downloads import download_verified, extract_zip_safe
from .hardware import detect_hardware, recommend_profile

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "automode_cn.py"
RUN_KEY = "AutoModeCN"


def health() -> dict | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:15722/__health", timeout=.8) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data if data.get("ok") else None
    except Exception:
        return None


def _service_script() -> Path:
    if DEFAULT_CONFIG.exists():
        try:
            configured = load_config().get("app_dir")
            if configured and Path(configured, "scripts", "automode_cn.py").exists():
                return Path(configured, "scripts", "automode_cn.py")
        except Exception:
            pass
    return SCRIPT


def port_available() -> bool:
    return health() is None


def start(_args=None) -> int:
    if health():
        print("AutoMode CN is already running.")
        return 0
    DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    executable = str(pythonw) if pythonw.exists() else sys.executable
    with open(DEFAULT_DIR / "service.stdout.log", "a", encoding="utf-8") as log_file:
        subprocess.Popen([executable, str(_service_script()), "service-run"], cwd=str(ROOT),
                         stdout=log_file, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | subprocess.DETACHED_PROCESS)
    for _ in range(50):
        if health():
            print("AutoMode CN started.")
            return 0
        time.sleep(.1)
    print("AutoMode CN failed to start; check ~/.automode-cn/service.stdout.log", file=sys.stderr)
    return 1


def stop(_args=None) -> int:
    state = health()
    pid = state.get("pid") if state else None
    pid_file = DEFAULT_DIR / "router.pid"
    if not pid and pid_file.exists():
        pid = int(pid_file.read_text(encoding="utf-8").strip())
    if pid and os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        print("Stopped AutoMode CN (pid %s)." % pid)
    else:
        print("AutoMode CN is not running.")
    return 0


def set_autostart(enabled: bool, script: Path = SCRIPT) -> None:
    if os.name != "nt":
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                        winreg.KEY_SET_VALUE) as key:
        if enabled:
            pythonw = Path(sys.executable).with_name("pythonw.exe")
            executable = str(pythonw) if pythonw.exists() else sys.executable
            winreg.SetValueEx(key, RUN_KEY, 0, winreg.REG_SZ,
                              '"%s" "%s" service-run' % (executable, script))
        else:
            try:
                winreg.DeleteValue(key, RUN_KEY)
            except FileNotFoundError:
                pass


def _detect_upstream(settings: dict) -> str:
    current = (settings.get("env") or {}).get("ANTHROPIC_BASE_URL")
    if current and "127.0.0.1:15722" not in current:
        return current
    try:
        with socket.create_connection(("127.0.0.1", 15721), timeout=.5):
            return "http://127.0.0.1:15721"
    except OSError:
        return "http://127.0.0.1:15721"


def _install_app(install_dir: Path) -> Path:
    app_dir = install_dir / "app"
    if app_dir.exists():
        shutil.rmtree(app_dir)
    app_dir.mkdir(parents=True)
    shutil.copytree(ROOT / "src", app_dir / "src", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "scripts", app_dir / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "models.json", app_dir / "models.json")
    return app_dir


def _find_runtime(install_dir: Path) -> Path:
    candidates = list(install_dir.rglob("llama-server.exe"))
    if not candidates:
        raise RuntimeError("llama-server.exe was not found in the runtime archive")
    return candidates[0]


def setup(args) -> int:
    if os.name != "nt":
        print("The first release supports Windows 11.", file=sys.stderr)
        return 1
    if not port_available():
        print("Port 15722 is already in use. Stop the existing classifier/router, then retry setup.", file=sys.stderr)
        return 1
    models = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))
    hardware = detect_hardware()
    recommended = recommend_profile(hardware)
    profile = args.profile or input("Profile [light/balanced] (recommended %s): " % recommended).strip() or recommended
    if profile not in models["profiles"]:
        print("Unknown profile: %s" % profile, file=sys.stderr)
        return 1
    if args.api_key_stdin:
        api_key = sys.stdin.buffer.read().decode("utf-8").strip()
    else:
        api_key = getpass.getpass("DeepSeek API key: ").strip()
    if not api_key:
        print("DeepSeek API key is required.", file=sys.stderr)
        return 1

    install_dir = Path(args.install_dir) if args.install_dir else DEFAULT_DIR
    install_dir.mkdir(parents=True, exist_ok=True)
    app_dir = _install_app(install_dir)
    runtime_zip = install_dir / "llama.cpp.zip"
    runtime_dir = install_dir / "runtime"
    print("Downloading pinned llama.cpp runtime...")
    download_verified(models["runtime"]["url"], runtime_zip, models["runtime"]["sha256"])
    extract_zip_safe(runtime_zip, runtime_dir)
    runtime_zip.unlink(missing_ok=True)
    runtime_path = _find_runtime(runtime_dir)

    selected = models["profiles"][profile]
    model_path = install_dir / "models" / selected["file"]
    print("Downloading %s (%s)..." % (profile, selected["size_label"]))
    download_verified(selected["url"], model_path, selected["sha256"])

    settings = load_settings() if SETTINGS.exists() else {}
    upstream = _detect_upstream(settings)
    config = {
        "version": 1,
        "install_dir": str(install_dir),
        "app_dir": str(app_dir),
        "router_url": "http://127.0.0.1:15722",
        "router_port": 15722,
        "upstream": upstream,
        "model_port": 18080,
        "profile": profile,
        "runtime_path": str(runtime_path),
        "model_path": str(model_path),
        "threads": selected["threads"],
        "context_size": selected["context_size"],
        "local_timeout": selected["local_timeout"],
        "deepseek_timeout": 8.0,
        "deepseek_model": "deepseek-flash",
        "idle_timeout": 180,
        "api_key": protect_secret(api_key),
    }
    if SETTINGS.exists():
        backup = SETTINGS.with_name(SETTINGS.name + ".bak-automode-cn-" + datetime.now().strftime("%Y%m%d%H%M%S"))
        shutil.copy2(SETTINGS, backup)
    settings, _ = reconcile_settings(settings, config)
    save_config(DEFAULT_CONFIG, config)
    save_settings(SETTINGS, settings)
    if not args.no_autostart:
        set_autostart(True, app_dir / "scripts" / "automode_cn.py")
    print("Detected: %s GB RAM, %s logical CPUs%s" %
          (hardware["ram_gb"], hardware["cpu_count"], ", " + hardware["gpu"] if hardware["gpu"] else ""))
    print("Installed profile: %s; upstream: %s" % (profile, upstream))
    return start(args)


def status(_args=None) -> int:
    state = health()
    print("Service: %s" % ("running" if state else "stopped"))
    if SETTINGS.exists():
        settings = load_settings()
        print("ANTHROPIC_BASE_URL: %s" % (settings.get("env") or {}).get("ANTHROPIC_BASE_URL", "(unset)"))
    if DEFAULT_CONFIG.exists():
        config = load_config()
        print("Profile: %s" % config.get("profile", "(unknown)"))
        print("Upstream: %s" % config.get("upstream", "(unknown)"))
    return 0 if state else 1


def doctor(_args=None) -> int:
    ok = bool(health())
    settings_ok = False
    if SETTINGS.exists():
        settings_ok = ((load_settings().get("env") or {}).get("ANTHROPIC_BASE_URL") == "http://127.0.0.1:15722")
    print("Router health: %s" % ("OK" if ok else "FAIL"))
    print("Settings takeover: %s" % ("OK" if settings_ok else "NOT ACTIVE"))
    print("Config guard: watches settings every 500ms")
    return 0 if ok and settings_ok else 1


def uninstall(args) -> int:
    stop(args)
    set_autostart(False)
    if SETTINGS.exists():
        settings = load_settings()
        upstream = "http://127.0.0.1:15721"
        if DEFAULT_CONFIG.exists():
            upstream = load_config().get("upstream", upstream)
        settings.setdefault("env", {})["ANTHROPIC_BASE_URL"] = upstream
        save_settings(SETTINGS, settings)
    if args.purge and DEFAULT_DIR.exists():
        shutil.rmtree(DEFAULT_DIR)
    print("AutoMode CN service and autostart removed. Plugin files can now be uninstalled with /plugin uninstall.")
    return 0


def service_run(_args=None) -> int:
    from .service import run_service
    run_service()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="automode-cn", description="Local-first AutoMode decision plugin")
    sub = parser.add_subparsers(dest="command", required=True)
    setup_parser = sub.add_parser("setup", help="Download runtime/model and configure Claude Code")
    setup_parser.add_argument("--profile", choices=["light", "balanced"])
    setup_parser.add_argument("--api-key-stdin", action="store_true")
    setup_parser.add_argument("--no-autostart", action="store_true")
    setup_parser.add_argument("--install-dir")
    setup_parser.set_defaults(func=setup)
    for name, function in (("start", start), ("stop", stop), ("status", status),
                           ("doctor", doctor), ("service-run", service_run)):
        sub.add_parser(name).set_defaults(func=function)
    uninstall_parser = sub.add_parser("uninstall")
    uninstall_parser.add_argument("--purge", action="store_true")
    uninstall_parser.set_defaults(func=uninstall)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)
