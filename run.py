"""Launcher (macOS, or Windows with a console: python run.py)."""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from flowlocal import config
    config.log("flowlocal starting")
    from flowlocal.app import main
    main()
except BaseException:
    try:
        from flowlocal import config
        config.log("flowlocal CRASHED:\n" + traceback.format_exc())
    except Exception:
        pass
    raise
