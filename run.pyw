import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

def selftest(wav):
    """`--selftest file.wav`: transcribe one 16 kHz mono file, log the result, exit.
    Checks a packaged build without touching the keyboard, mic or a running copy."""
    import wave
    import numpy as np
    from flowlocal import config, stt
    with wave.open(wav, "rb") as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    text = stt.transcribe(audio, dict(config.DEFAULTS), lambda: False)
    config.log(f"selftest: {text!r}")


try:
    from flowlocal import config
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        selftest(sys.argv[2])
        sys.exit(0)
    config.log("flowlocal starting")
    from flowlocal.app import main
    main()
except SystemExit:
    raise
except BaseException:
    # pythonw has no console, so crashes were invisible. Log them.
    try:
        from flowlocal import config
        config.log("flowlocal CRASHED:\n" + traceback.format_exc())
    except Exception:
        pass
    raise
