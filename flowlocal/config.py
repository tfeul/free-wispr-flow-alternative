"""Settings file (created on first run):
Windows: %APPDATA%\\flowlocal\\config.toml
macOS:   ~/Library/Application Support/flowlocal/config.toml
"""
import os
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

if IS_MAC:
    CONFIG_DIR = Path.home() / "Library" / "Application Support" / "flowlocal"
elif IS_WIN:
    CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "flowlocal"
else:
    CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "flowlocal"
CONFIG_PATH = CONFIG_DIR / "config.toml"
LOG_PATH = CONFIG_DIR / "flowlocal.log"

DEFAULT_HOTKEY = "right option" if IS_MAC else "right ctrl"
PASTE_KEYS = "Cmd+V" if IS_MAC else "Ctrl+V"

DEFAULT_TOML = """\
# flowlocal settings. Use the menu "Reload settings" after editing.

# Push-to-talk key.
# Windows: "right ctrl", "right alt", "right shift", "caps lock", "f13".."f24", ...
# macOS:   "right option", "right cmd", "right ctrl", "right shift", "f13".."f19"
hotkey = "__HOTKEY__"

# Microphone: "" = your system default input. Or set part of a device name
# (e.g. "usb"); then ONLY a matching device is used - if it is not connected
# nothing is recorded (no fallback to other mics).
mic = ""

# Releasing within this many seconds counts as a tap, not a hold.
tap_threshold = 0.25
# Two taps within this many seconds start a hands-free session.
double_tap_window = 0.45
# Hard stop for any recording (seconds).
max_record_seconds = 300
# Ignore recordings shorter than this (seconds).
min_seconds = 0.4

# Speech-to-text: "local" (faster-whisper, offline) or "api"
# (Groq if GROQ_API_KEY is set, else OpenAI if OPENAI_API_KEY is set;
#  falls back to local if no key or the request fails).
stt = "local"
local_model = "small.en"   # base.en (fastest) | small.en | small | medium.en | medium
language = "en"            # "auto" to detect (use a non-.en model)
device = "auto"            # "auto" (NVIDIA GPU if usable, else cpu) | "cuda" | "cpu"
# Higher = more accurate but slower (1 = fastest). 5 is a good balance on a GPU.
beam_size = 5
# Names / jargon the model should expect, space separated (keep it short, ~20 words).
vocabulary = ""
# Extra recording after you release the key, so the last word isn't clipped.
tail_ms = 250

# Cleanup of the raw transcript (filler words, punctuation, casing).
# llm: auto = first key found among GROQ_API_KEY, OPENAI_API_KEY,
# ANTHROPIC_API_KEY; with no key (or offline / error) a built-in free rule-based
# cleanup is used instead. "none" inserts the raw transcript.
cleanup = true
llm = "auto"               # auto | groq | openai | anthropic | none
llm_model = ""             # empty = provider default

# "clipboard" (default: just copy; you press __PASTE__), "paste" (copy + auto __PASTE__)
# or "type" (simulated keystrokes). Terminals that paste with Ctrl+Shift+V: use "type".
insert = "clipboard"
# "paste"/"type" only. true: put your previous (text) clipboard back afterwards.
restore_clipboard = true

# Always fix these words after transcription (case-insensitive, whole words).
# Example:  [replacements]
#           "post gress" = "Postgres"
[replacements]
"""

DEFAULTS = {
    "hotkey": DEFAULT_HOTKEY, "mic": "", "tap_threshold": 0.25, "double_tap_window": 0.45,
    "max_record_seconds": 300, "min_seconds": 0.4, "stt": "local",
    "local_model": "small.en", "device": "auto", "language": "en", "cleanup": True,
    "llm": "auto", "llm_model": "", "insert": "clipboard",
    "restore_clipboard": True,
    "beam_size": 5, "vocabulary": "", "tail_ms": 250, "replacements": {},
}

_current = dict(DEFAULTS)


def load() -> dict:
    global _current
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(
            DEFAULT_TOML.replace("__HOTKEY__", DEFAULT_HOTKEY).replace("__PASTE__", PASTE_KEYS),
            encoding="utf-8")
    cfg = dict(DEFAULTS)
    try:
        cfg.update(tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8-sig")))
    except Exception as e:
        log(f"config error, using defaults: {e}")
    hk = str(cfg["hotkey"]).lower().replace("_", " ").strip()
    if IS_WIN and hk.startswith("left "):  # the keyboard lib names left-side keys without "left"
        hk = hk[5:]
    if IS_MAC:
        hk = hk.replace("alt", "option").replace("command", "cmd")
    cfg["hotkey"] = hk
    _current = cfg
    return cfg


def get() -> dict:
    return _current


def load_env():
    from dotenv import load_dotenv
    load_dotenv(CONFIG_DIR / ".env")
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def key(name: str) -> str:
    return os.environ.get(name, "").strip()


def log(msg: str):
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass
    try:
        print(f"[flowlocal] {msg}")
    except Exception:  # no console (pythonw)
        pass
