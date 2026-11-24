import sys
import time

import pyperclip

if sys.platform == "win32":
    import keyboard

    def _paste():
        keyboard.send("ctrl+v")

    def _type(text):
        keyboard.write(text, delay=0)
else:
    _kb = None

    def _ctl():
        global _kb
        if _kb is None:
            from pynput.keyboard import Controller
            _kb = Controller()
        return _kb

    def _paste():
        from pynput.keyboard import Key
        mod = Key.cmd if sys.platform == "darwin" else Key.ctrl
        kb = _ctl()
        with kb.pressed(mod):
            kb.press("v")
            kb.release("v")

    def _type(text):
        _ctl().type(text)


def insert(text: str, cfg: dict):
    if cfg["insert"] == "clipboard":  # copy only; you paste when ready
        pyperclip.copy(text)
        return
    prev = None
    if cfg["restore_clipboard"]:
        try:
            prev = pyperclip.paste()
        except Exception:
            prev = None
    pyperclip.copy(text)  # transcript stays on the clipboard unless restored
    time.sleep(0.05)
    if cfg["insert"] == "type":
        _type(text)
    else:
        _paste()
    if prev is not None:
        time.sleep(0.4)  # let the target app read the clipboard first
        pyperclip.copy(prev)
