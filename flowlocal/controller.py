"""Hotkey state machine: hold-to-talk, double-tap hands-free, Esc cancel."""
import threading
import time

import numpy as np

from . import cleanup, config, insert, stt
from .recorder import RATE, Recorder

HOLD_MSG = "Listening — release to send"
HANDS_MSG = "Hands-free — tap to stop · Esc cancels"


class Controller:
    def __init__(self, pill, notify):
        self.pill, self.notify = pill, notify
        self.rec = Recorder()
        self.lock = threading.RLock()
        self.enabled = True
        self.state = "idle"          # idle | hold | hands
        self.hot_down = False
        self.press_t = 0.0
        self.last_tap = 0.0
        self.timer = None
        self.gen = 0                 # bumped by Esc to cancel in-flight jobs
        self.jobs = 0
        self.inserting = False

    # ---- keyboard hook (passive: never suppresses keys, so Esc still reaches the app)
    def on_key(self, e):
        if self.inserting:  # ignore our own simulated Ctrl+V
            return
        try:
            name = (e.name or "").lower()
            if e.event_type == "down" and name == "esc":
                self.escape()
            elif name == config.get()["hotkey"]:
                if e.event_type == "down":
                    if not self.hot_down:
                        self.hot_down = True
                        self.on_press()
                else:
                    self.hot_down = False
                    self.on_release()
        except Exception as ex:
            config.log(f"hook error: {ex}")

    def set_enabled(self, on):
        with self.lock:
            self.enabled = on
            if not on:
                self._cancel_rec()

    def on_press(self):
        with self.lock:
            if not self.enabled:
                return
            now = time.monotonic()
            if self.state == "hands":
                self._finish()
            elif self.state == "idle":
                cfg = config.get()
                self.press_t = now
                if now - self.last_tap <= cfg["double_tap_window"]:
                    self.last_tap = 0.0
                    self._start("hands")
                else:
                    self._start("hold")

    def on_release(self):
        with self.lock:
            if self.state != "hold":
                return
            now = time.monotonic()
            if now - self.press_t < config.get()["tap_threshold"]:
                self._cancel_rec()
                self.last_tap = now
            else:
                self._finish()

    def escape(self):
        with self.lock:
            if self.state != "idle":
                self._cancel_rec()
            elif self.jobs:
                self.gen += 1
                self.pill.hide()

    # ---- internals (call with lock held)
    def _start(self, mode):
        try:
            self.rec.start()
        except Exception as e:
            self.notify(f"Microphone error: {e}")
            return
        self.state = mode
        self.pill.show(HOLD_MSG if mode == "hold" else HANDS_MSG,
                       "hold" if mode == "hold" else "hands")
        self.timer = threading.Timer(config.get()["max_record_seconds"], self._auto_stop)
        self.timer.daemon = True
        self.timer.start()

    def _auto_stop(self):
        with self.lock:
            if self.state != "idle":
                self.notify("Recording stopped: 5 minute limit reached.")
                self._finish()

    def _end_timer(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None

    def _cancel_rec(self):
        self._end_timer()
        self.rec.stop()
        self.state = "idle"
        if self.jobs:
            self.pill.show("Transcribing…", "busy")
        else:
            self.pill.hide()

    def _finish(self):
        self._end_timer()
        tail = float(config.get().get("tail_ms", 0)) / 1000
        if tail > 0:
            time.sleep(min(tail, 1.0))  # keep recording briefly so the last word isn't clipped
        audio = self.rec.stop()
        self.state = "idle"
        self.jobs += 1
        self.pill.show("Transcribing…", "busy")
        threading.Thread(target=self._run, args=(audio, self.gen), daemon=True).start()

    def _note(self, msg, secs=1.5):
        self.pill.show(msg, "busy")
        time.sleep(secs)

    def _run(self, audio, gen):
        cancelled = lambda: gen != self.gen
        cfg = config.get()
        try:
            secs = len(audio) / RATE
            peak = float(np.abs(audio).max()) if len(audio) else 0.0
            config.log(f"recorded {secs:.1f}s peak={peak:.4f}")
            if secs < cfg["min_seconds"]:
                self._note("Too short")
                return
            if peak < 0.003:
                self._note("Mic silent - check input level")
                return
            t0 = time.monotonic()
            text = stt.transcribe(audio, cfg, cancelled)
            config.log(f"transcript ({time.monotonic() - t0:.1f}s, {stt.backend(cfg)}/{cfg['device']}): {text!r}")
            if cancelled():
                return
            if not text:
                self._note("No speech heard")
                return
            self.pill.show("Cleaning up…", "busy")
            t0 = time.monotonic()
            text = cleanup.clean(text, cfg, cancelled)
            config.log(f"cleanup {time.monotonic() - t0:.1f}s")
            if cancelled():
                return
            config.log(f"inserting: {text!r}")
            self.inserting = True
            try:
                t0 = time.monotonic()
                insert.insert(text, cfg)
                config.log(f"insert {time.monotonic() - t0:.1f}s")
            finally:
                self.inserting = False
                self.hot_down = False
            if cfg["insert"] == "clipboard":  # outside the block above so the hotkey stays live
                self._note("Copied to clipboard — " + config.PASTE_KEYS + " to paste", 2.5)
        except stt.Cancelled:
            pass
        except Exception as e:
            config.log(f"job error: {e}")
            self.notify(f"Error: {e}")
        finally:
            with self.lock:
                self.jobs -= 1
                if self.jobs == 0 and self.state == "idle":
                    self.pill.hide()
