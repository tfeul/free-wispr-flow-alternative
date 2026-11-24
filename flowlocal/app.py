"""Entry point: picks the platform app (Windows tray / macOS menu bar)."""
import sys


def main():
    if sys.platform == "win32":
        from .app_win import main as run
    elif sys.platform == "darwin":
        from .app_mac import main as run
    else:
        raise SystemExit("flowlocal supports Windows and macOS only.")
    run()
