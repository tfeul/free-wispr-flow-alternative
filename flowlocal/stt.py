import io
import sys
import threading
import wave

import numpy as np
import requests

from . import config
from .recorder import RATE


class Cancelled(Exception):
    pass


def run_cancellable(fn, cancelled):
    """Run fn in a thread; raise Cancelled as soon as `cancelled()` is true."""
    box = {}

    def target():
        try:
            box["v"] = fn()
        except BaseException as e:
            box["e"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.1)
        if cancelled():
            raise Cancelled()
    if "e" in box:
        raise box["e"]
    return box["v"]


_model = None
_model_name = None
_model_lock = threading.Lock()


def _add_cuda_dlls():
    """Make the pip-installed nvidia-cublas/cudnn DLLs findable (Windows)."""
    import os, site
    if sys.platform != "win32":
        return
    roots = site.getsitepackages() + [site.getusersitepackages()]
    for root in roots:
        for sub in ("cublas", "cudnn", "cuda_runtime"):
            d = os.path.join(root, "nvidia", sub, "bin")
            if os.path.isdir(d):
                os.add_dll_directory(d)
                os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]


def _cuda_usable() -> bool:
    """Cheap check: an NVIDIA GPU is visible (CPU stays the safe default otherwise)."""
    import shutil
    return sys.platform != "darwin" and shutil.which("nvidia-smi") is not None


def _get_model(name):
    global _model, _model_name
    if _model is None or _model_name != name:
        from faster_whisper import WhisperModel
        dev = config.get()["device"]
        if dev == "auto":
            dev = "cuda" if _cuda_usable() else "cpu"
        if dev == "cuda":
            _add_cuda_dlls()
            try:
                m = WhisperModel(name, device="cuda", compute_type="float16")
                # force a real GPU pass now so missing DLLs fail here, not mid-dictation
                list(m.transcribe(np.zeros(16000, np.float32), beam_size=1)[0])
                _model = m
            except Exception as e:
                config.log(f"GPU unavailable ({e}); using CPU")
                _model = WhisperModel(name, device="cpu", compute_type="int8")
        else:
            _model = WhisperModel(name, device="cpu", compute_type="int8")
        _model_name = name
    return _model


def preload():
    cfg = config.get()
    if backend(cfg) == "local":
        with _model_lock:
            _get_model(cfg["local_model"])


def backend(cfg) -> str:
    if cfg["stt"] == "api":
        if config.key("GROQ_API_KEY"):
            return "groq"
        if config.key("OPENAI_API_KEY"):
            return "openai"
    return "local"


def normalize(audio: np.ndarray) -> np.ndarray:
    """Boost quiet mics so the VAD/model hear them (peak -> ~0.9, gain capped)."""
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    if peak < 1e-4:
        return audio
    return np.clip(audio * min(0.9 / peak, 30.0), -1, 1).astype(np.float32)


def transcribe(audio: np.ndarray, cfg: dict, cancelled) -> str:
    audio = normalize(audio)
    b = backend(cfg)
    if b != "local":
        try:
            return run_cancellable(lambda: _api(audio, cfg, b), cancelled)
        except Cancelled:
            raise
        except Exception as e:
            config.log(f"{b} transcription failed, using local model: {e}")
    return _local(audio, cfg, cancelled)


def decode_args(cfg) -> dict:
    """Decoding settings, shared with tools/accuracy_test.py so it measures what ships."""
    return dict(
        language=None if cfg["language"] == "auto" else cfg["language"],
        beam_size=int(cfg["beam_size"]),
        condition_on_previous_text=False,
        hotwords=(cfg["vocabulary"].strip() or None),
        vad_filter=True,
        vad_parameters={"threshold": 0.25, "min_silence_duration_ms": 600, "speech_pad_ms": 400})


def _local(audio, cfg, cancelled):
    with _model_lock:
        model = _get_model(cfg["local_model"])
        segments, _ = model.transcribe(audio, **decode_args(cfg))
        parts = []
        for s in segments:  # lazy generator: stopping here aborts inference
            if cancelled():
                raise Cancelled()
            parts.append(s.text)
    return "".join(parts).strip()


def _api(audio, cfg, provider):
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    if provider == "groq":
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        key, model = config.key("GROQ_API_KEY"), "whisper-large-v3-turbo"
    else:
        url = "https://api.openai.com/v1/audio/transcriptions"
        key, model = config.key("OPENAI_API_KEY"), "whisper-1"
    data = {"model": model}
    if cfg["language"] != "auto":
        data["language"] = cfg["language"]
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"},
                      files={"file": ("audio.wav", buf.getvalue(), "audio/wav")},
                      data=data, timeout=60)
    r.raise_for_status()
    return r.json()["text"].strip()
