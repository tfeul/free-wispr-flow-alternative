"""Global key listener, passive (never suppresses keys, so Esc still reaches your app).

Calls handler(event) with event.name (lowercase, e.g. "right ctrl", "esc")
and event.event_type ("down" | "up"). Windows uses `keyboard`, macOS `pynput`.
"""
import sys
from types import SimpleNamespace

if sys.platform == "win32":
    import keyboard

    def start(handler):
        keyboard.hook(handler)

    def stop():
        keyboard.unhook_all()

else:
    _listener = None

    def _name(key) -> str:
        n = getattr(key, "name", None) or getattr(key, "char", None) or ""
        alt = "option" if sys.platform == "darwin" else "alt"
        return {
            "alt_r": f"right {alt}", "alt": f"left {alt}", "alt_l": f"left {alt}",
            "alt_gr": f"right {alt}",
            "cmd_r": "right cmd", "cmd": "left cmd", "cmd_l": "left cmd",
            "ctrl_r": "right ctrl", "ctrl": "left ctrl", "ctrl_l": "left ctrl",
            "shift_r": "right shift", "shift": "left shift", "shift_l": "left shift",
            "caps_lock": "caps lock",
        }.get(n, str(n).lower())

    def start(handler):
        global _listener
        from pynput import keyboard as pk

        def make(kind):
            def cb(key):
                try:
                    handler(SimpleNamespace(name=_name(key), event_type=kind))
                except Exception:
                    pass
            return cb

        _listener = pk.Listener(on_press=make("down"), on_release=make("up"))
        _listener.daemon = True
        _listener.start()

    def stop():
        if _listener:
            _listener.stop()
