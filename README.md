# flowlocal — a free, offline Wispr Flow alternative

**Hold a key, talk, let go — your words are typed wherever your cursor is.**
Runs 100% on your own computer with [faster-whisper](https://github.com/SYSTRAN/faster-whisper). No account, no subscription, no telemetry, no API key.

> Not affiliated with Wispr Flow. This is an independent open-source project.

![Demo: hold a key, talk, release — text is pasted at your cursor](docs/demo.gif)

## ⬇️ Download

| I have no idea what Python is (Windows) | I already have Python (Windows / Mac / Linux) |
|---|---|
| **[⬇ Download flowlocal for Windows](https://github.com/tfeul/free-wispr-flow-alternative/releases/latest/download/flowlocal-windows-no-python.zip)** (~110 MB). Unzip, open the folder, double-click **`flowlocal.exe`**. Nothing to install. | **[⬇ Download the source ZIP](https://github.com/tfeul/free-wispr-flow-alternative/archive/refs/heads/main.zip)**, unzip, then follow the table below. |

Windows may show a "SmartScreen / unknown publisher" warning for the `.exe`, because it isn't code-signed: click **More info → Run anyway**.

## Install with Python (2 minutes)

After unzipping the source ZIP:

| | Windows 10/11 | macOS 12+ | Linux (X11) |
|---|---|---|---|
| 1 | Install [Python 3.10+](https://www.python.org/downloads/) (tick **Add to PATH**) | Install [Python 3.10+](https://www.python.org/downloads/) | `sudo apt install python3-venv python3-tk xclip` |
| 2 | Double-click **`install.bat`** | Double-click **`install.command`** (first time: right-click → Open) | `bash install.sh` |
| 3 | Hold **Right Ctrl**, talk, release | Hold **Right Option**, talk, release | Hold **Right Ctrl**, talk, release |

The first launch downloads the speech model once (~500 MB). After that it works fully offline.

> **macOS and Linux status:** these ports were written without access to a Mac or Linux machine, so they are untested. They should work; please [open an issue](../../issues) if they don't. Linux needs an X11 session (Wayland blocks global hotkeys).

### macOS permissions
Allow the app you launched from (e.g. Terminal) under **System Settings → Privacy & Security** for **Microphone**, **Input Monitoring** and **Accessibility**, then restart flowlocal.

## Use
- **Hold** the hotkey: record; **release**: transcribe + paste.
- **Double-tap**: hands-free; tap once more to stop (auto-stops after 5 min).
- **Esc**: cancel recording or a running transcription.
- Tray (Windows) / menu bar 🎙 (Mac): Enabled, Launch at login, Open settings file, Reload settings, Quit.

## Settings
Edited via the tray/menu-bar item **Open settings file**:
- Windows: `%APPDATA%\flowlocal\config.toml`
- macOS: `~/Library/Application Support/flowlocal/config.toml`

Hotkey, microphone, model size (`base.en` fastest → `medium.en` most accurate), language, paste vs. type, clipboard restore, GPU/CPU.

## Free by default
- Transcription is local; an NVIDIA GPU is used automatically on Windows if present, otherwise CPU.
- Cleanup (removes "um/uh", capitalizes, adds a final period) is built in and offline. For smarter cleanup add a free [Groq](https://console.groq.com) key — copy `.env.example` to `.env`.
- The only network calls are the one-time model download and any API keys you add yourself.

## Troubleshooting
- **Nothing happens / no text:** check your OS microphone permission; see `flowlocal.log` in the settings folder.
- **Doesn't work in an admin window (Windows):** keyboard hooks can't see elevated apps. Run flowlocal as admin if you need that.
- **Terminal pastes with Ctrl+Shift+V:** set `insert = "type"`.
- **Antivirus warning:** global keyboard hooks look like keyloggers to some scanners. The code is ~600 lines — read it.
- **Slow on an older Mac/PC:** set `local_model = "base.en"`.
- Clipboard restore only preserves plain text.

## Development
```
python -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt   # Windows: .venv\Scripts\...
python -m pytest
python run.py        # run with logs
```

MIT licensed.
