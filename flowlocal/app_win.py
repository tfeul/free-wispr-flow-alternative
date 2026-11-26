"""Tray app + entry point."""
import os
import sys
import threading
import winreg
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

from . import config, hotkeys, stt
from .controller import Controller
from .pill import Pill

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "flowlocal"
LAUNCHER = Path(__file__).resolve().parent.parent / "run.pyw"


def autostart_on() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            if getattr(sys, "frozen", False):  # packaged flowlocal.exe
                cmd = f'"{sys.executable}"'
            else:
                exe = Path(sys.executable).with_name("pythonw.exe")
                exe = exe if exe.exists() else Path(sys.executable)
                cmd = f'"{exe}" "{LAUNCHER}"'
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass


def make_icon(on: bool) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = (255, 255, 255, 255) if on else (140, 140, 140, 255)
    d.rounded_rectangle((22, 6, 42, 38), radius=10, fill=col)       # mic body
    d.arc((14, 20, 50, 52), 0, 180, fill=col, width=4)               # cradle
    d.line((32, 52, 32, 60), fill=col, width=4)
    d.line((22, 60, 42, 60), fill=col, width=4)
    return img


def main():
    import ctypes
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\flowlocal-single-instance")
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        config.log("flowlocal is already running; exiting this copy.")
        return
    config.load_env()
    config.load()
    pill = Pill()
    icon = None

    def notify(msg):
        config.log(msg)
        if icon:
            try:
                icon.notify(msg, "flowlocal")
            except Exception:
                pass

    ctrl = Controller(pill, notify)

    def toggle_enabled(i, item):
        ctrl.set_enabled(not ctrl.enabled)
        i.icon = make_icon(ctrl.enabled)

    def toggle_login(i, item):
        set_autostart(not autostart_on())

    def reload_cfg(i, item):
        config.load()
        threading.Thread(target=_preload, daemon=True).start()
        notify("Settings reloaded.")

    def open_cfg(i, item):
        os.startfile(config.CONFIG_PATH)

    def quit_app(i, item):
        hotkeys.stop()
        i.stop()
        os._exit(0)

    def _preload():
        try:
            stt.preload()  # downloads the model once on first run
            notify(f"Ready. Hold {config.get()['hotkey'].title()} and talk.")
        except Exception as e:
            notify(f"Model load failed: {e}")

    hotkeys.start(ctrl.on_key)  # passive hook; nothing is suppressed
    threading.Thread(target=_preload, daemon=True).start()

    icon = pystray.Icon("flowlocal", make_icon(True), "flowlocal", pystray.Menu(
        pystray.MenuItem("Enabled", toggle_enabled, checked=lambda i: ctrl.enabled),
        pystray.MenuItem("Launch at login", toggle_login, checked=lambda i: autostart_on()),
        pystray.MenuItem("Open settings file", open_cfg),
        pystray.MenuItem("Reload settings", reload_cfg),
        pystray.MenuItem("Quit", quit_app),
    ))
    icon.run()
