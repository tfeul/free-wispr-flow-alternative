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
    # pythonw has no console, so crashes were invisible. Log them.
    try:
        from flowlocal import config
        config.log("flowlocal CRASHED:\n" + traceback.format_exc())
    except Exception:
        pass
    raise
