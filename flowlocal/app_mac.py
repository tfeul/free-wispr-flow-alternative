"""macOS menu bar app (rumps owns the main thread)."""
import fcntl
import os
import plistlib
import subprocess
import sys
import threading
from pathlib import Path

import rumps

from . import config, hotkeys, stt
from .controller import Controller

LABEL = "com.flowlocal"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LAUNCHER = Path(__file__).resolve().parent.parent / "run.py"
LOCK_PATH = config.CONFIG_DIR / "lock"

TITLES = {"hold": "🔴 Listening", "hands": "🟠 Hands-free", "busy": "⏳"}
IDLE_TITLE = "🎙"


def autostart_on() -> bool:
    return PLIST.exists()


def set_autostart(on: bool):
    uid = str(os.getuid())
    if on:
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        with open(PLIST, "wb") as f:
            plistlib.dump({
                "Label": LABEL,
                "ProgramArguments": [sys.executable, str(LAUNCHER)],
                "RunAtLoad": True,
                "KeepAlive": False,
                "ProcessType": "Interactive",
            }, f)
        subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(PLIST)], capture_output=True)
    else:
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{LABEL}"], capture_output=True)
        PLIST.unlink(missing_ok=True)


class MenuBarPill:
    """Same show/hide interface as the Windows pill, drawn in the menu bar title."""

    def __init__(self):
        self.app = None
        self._timer = None

    def show(self, text, kind="hold"):
        if self.app is None:
            return
        title = TITLES.get(kind, IDLE_TITLE)
        if kind == "busy" and text not in ("Transcribing…", "Cleaning up…"):
            title = "⏳ " + text  # short status message ("Too short", ...)
        self.app.title = title

    def hide(self):
        if self.app is not None:
            self.app.title = IDLE_TITLE


def main():
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        config.log("flowlocal is already running; exiting this copy.")
        return
    config.load_env()
    config.load()

    pill = MenuBarPill()
    app = rumps.App("flowlocal", title=IDLE_TITLE, quit_button=None)
    pill.app = app

    def notify(msg):
        config.log(msg)
        try:
            rumps.notification("flowlocal", "", msg)
        except Exception:
            pass

    ctrl = Controller(pill, notify)

    def toggle_enabled(item):
        ctrl.set_enabled(not ctrl.enabled)
        item.state = ctrl.enabled

    def toggle_login(item):
        set_autostart(not autostart_on())
        item.state = autostart_on()

    def _preload():
        try:
            stt.preload()  # downloads the model once on first run
            notify(f"Ready. Hold {config.get()['hotkey'].title()} and talk.")
        except Exception as e:
            notify(f"Model load failed: {e}")

    def reload_cfg(_):
        config.load()
        threading.Thread(target=_preload, daemon=True).start()
        notify("Settings reloaded.")

    def open_cfg(_):
        subprocess.run(["open", str(config.CONFIG_PATH)])

    def quit_app(_):
        hotkeys.stop()
        rumps.quit_application()
        os._exit(0)

    enabled = rumps.MenuItem("Enabled", callback=toggle_enabled)
    enabled.state = True
    login = rumps.MenuItem("Launch at login", callback=toggle_login)
    login.state = autostart_on()
    app.menu = [
        enabled, login,
        rumps.MenuItem("Open settings file", callback=open_cfg),
        rumps.MenuItem("Reload settings", callback=reload_cfg),
        None,
        rumps.MenuItem("Quit", callback=quit_app),
    ]

    hotkeys.start(ctrl.on_key)
    threading.Thread(target=_preload, daemon=True).start()
    app.run()
