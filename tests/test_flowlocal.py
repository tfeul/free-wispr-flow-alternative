import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from flowlocal import cleanup, config, controller, recorder, stt


def test_rules_cleanup():
    out = cleanup._rules("um so i think uh we should go. you know, it works")
    assert out == "So I think we should go. It works."


def test_mic_missing_raises_and_never_falls_back():
    with pytest.raises(recorder.MicNotFound):
        recorder.find_mic("definitely-not-a-real-mic-xyz")


def test_recorder_refuses_missing_named_mic():
    config.get()["mic"] = "definitely-not-a-real-mic-xyz"
    with pytest.raises(recorder.MicNotFound):
        recorder.Recorder().start()
    config.get()["mic"] = ""


def test_stt_backend_selection(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert stt.backend({"stt": "api"}) == "local"
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    assert stt.backend({"stt": "api"}) == "openai"
    monkeypatch.setenv("GROQ_API_KEY", "x")
    assert stt.backend({"stt": "api"}) == "groq"
    assert stt.backend({"stt": "local"}) == "local"


def test_llm_pick_none_without_keys(monkeypatch):
    for k in ("GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert cleanup._pick({"llm": "auto", "llm_model": ""}) is None


class FakeRec:
    def __init__(self):
        self.started = 0
        self.stopped = 0

    def start(self):
        self.started += 1

    def stop(self):
        self.stopped += 1
        return np.zeros(0, np.float32)


def make():
    config.load()
    cfg = config.get()
    cfg.update(tap_threshold=0.2, double_tap_window=0.5)
    pill = SimpleNamespace(shows=[], show=lambda *a: pill.shows.append(a), hide=lambda: pill.shows.append("hide"))
    c = controller.Controller(pill, lambda m: None)
    c.rec = FakeRec()
    return c


def test_hold_then_release_finishes():
    c = make()
    c.on_press()
    assert c.state == "hold"
    time.sleep(0.3)
    c.on_release()
    assert c.state == "idle" and c.jobs >= 0


def test_double_tap_handsfree_and_stop():
    c = make()
    c.on_press(); c.on_release()          # quick tap: dropped
    assert c.state == "idle"
    c.on_press()                          # second press -> hands-free
    assert c.state == "hands"
    c.on_release()
    assert c.state == "hands"             # release ignored
    c.on_press()                          # tap stops
    assert c.state == "idle"


def test_escape_cancels_recording():
    c = make()
    c.on_press()
    c.escape()
    assert c.state == "idle"


def test_escape_cancels_inflight_job():
    c = make()
    g = c.gen
    c.jobs = 1
    c.escape()
    assert c.gen == g + 1


def test_auto_stop():
    c = make()
    config.get()["max_record_seconds"] = 0.2
    c.on_press(); c.on_press  # hold
    time.sleep(0.5)
    assert c.state == "idle"


def test_disabled_ignores_hotkey():
    c = make()
    c.set_enabled(False)
    c.on_press()
    assert c.state == "idle"


def test_replacements():
    out = cleanup.apply_replacements("we use post gress and Post Gress.", {"post gress": "Postgres"})
    assert out == "we use Postgres and Postgres."


def test_default_toml_parses_and_has_new_keys():
    import tomllib
    cfg = tomllib.loads(config.DEFAULT_TOML.replace("__HOTKEY__", "right ctrl").replace("__PASTE__", "Ctrl+V"))
    assert cfg["beam_size"] == 5 and cfg["replacements"] == {}
