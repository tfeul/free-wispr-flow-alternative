import threading

import numpy as np
import sounddevice as sd

from . import config

RATE = 16000


class MicNotFound(Exception):
    pass


def find_mic(name: str) -> int:
    """Index of the input device whose name contains `name` (case-insensitive).
    Never falls back to another device."""
    try:  # rescan so a mic plugged in after launch is seen
        sd._terminate()
        sd._initialize()
    except Exception:
        pass
    want = name.lower()
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and want in d["name"].lower():
            return i
    raise MicNotFound(f'Mic "{name}" not found (not connected?). Not recording.')


class Recorder:
    def __init__(self):
        self._chunks = []
        self._stream = None
        self._lock = threading.Lock()

    def start(self):
        self.stop()
        name = (config.get()["mic"] or "").strip()
        dev = find_mic(name) if name else None  # None = system default input

        def cb(indata, frames, t, status):
            self._chunks.append(indata[:, 0].copy())

        self._stream = sd.InputStream(device=dev, samplerate=RATE, channels=1,
                                      dtype="float32", callback=cb)
        self._stream.start()

    def stop(self) -> np.ndarray:
        """Stop and return mono float32 audio at 16 kHz (empty if idle)."""
        with self._lock:
            s, self._stream = self._stream, None
            if s is not None:
                s.stop()
                s.close()
            chunks, self._chunks = self._chunks, []
        return np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
