# flowlocal

Push-to-talk dictation that runs entirely on your computer. Hold a key, speak, let go, and the text is copied to your clipboard, ready to paste with Ctrl+V (Cmd+V on macOS). It's a free alternative to Wispr Flow: no account, no subscription, no telemetry, and nothing is uploaded. Speech is transcribed locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

Works on Windows, macOS and Linux (X11). Not affiliated with Wispr Flow.

![Hold the key, talk, release: the text is copied to the clipboard, then pasted with Ctrl+V](docs/demo.gif)

## Speed and accuracy

Text is ready almost as soon as you let go of the key. Measured with the default `small.en` model on clips 7 to 16 seconds long:

| Hardware | Transcription time per clip | Word accuracy |
|---|---|---|
| NVIDIA RTX 4070 Laptop GPU | about 0.2 s | 96% |
| CPU only (16-thread laptop) | about 1.2 s | 95% |

The app also records for another 0.25 s after you release the key so the last word isn't cut off.

The test was deliberately hard (names, drug names, numbers, acronyms, tongue twisters). With the unusual words added to the `vocabulary` setting, accuracy rose to about 98%. Simulated versions of the same recordings, much quieter, clipping loud, or 25% faster, scored about the same as the originals; added background noise dropped it to about 93%.

Read these as a guide only: it was one speaker, 11 sentences and about 175 words, and whispering and mumbling were not tested. Larger models (`medium.en`, `large-v3-turbo`) were not reliably better on this set and were slower. Check your own voice with `tools/accuracy_test.py`.

## Download

**Windows, no Python needed:** [flowlocal-windows-no-python.zip](https://github.com/tfeul/free-wispr-flow-alternative/releases/latest/download/flowlocal-windows-no-python.zip) (about 110 MB). Unzip it and run `flowlocal.exe`. Windows SmartScreen may warn that the app is from an unknown publisher because it isn't code-signed; choose *More info*, then *Run anyway*.

> [!WARNING]
> Very little testing has been done on the Mac and Linux versions. If something breaks, please [open an issue](https://github.com/tfeul/free-wispr-flow-alternative/issues) and attach `flowlocal.log`.

**Windows, macOS or Linux, if you have Python 3.10+:** [download the source](https://github.com/tfeul/free-wispr-flow-alternative/archive/refs/heads/main.zip), unzip it, and run the installer for your system:

| System | Before | Install |
|---|---|---|
| Windows 10/11 | Python 3.10+ with "Add to PATH" ticked | double-click `install.bat` |
| macOS 12+ | Python 3.10+ | double-click `install.command` (first time: right-click, Open) |
| Linux (X11) | `sudo apt install python3-venv python3-tk xclip` | `bash install.sh` |

The installers create a private virtual environment in the folder, install the dependencies, and start the app. On Windows they also add Start menu and Desktop shortcuts, and install GPU support if an NVIDIA card is detected.

The first launch downloads the speech model once (about 500 MB for the default `small.en`). After that it works offline.

## Using it

| Action | Windows / Linux | macOS |
|---|---|---|
| Record while held | hold Right Ctrl | hold Right Option |
| Hands-free mode | double-tap, tap again to stop | same |
| Cancel | Esc | Esc |

Recordings stop automatically after 5 minutes. The tray icon (Windows, Linux) or the menu bar item (macOS) has Enabled, Launch at login, Open settings file, Reload settings and Quit.

### macOS permissions

Under System Settings, Privacy & Security, allow the app you started flowlocal from (for example Terminal) for **Microphone**, **Input Monitoring** and **Accessibility**, then restart flowlocal.

## Settings

Use *Open settings file* from the tray or menu bar, or edit it directly:

- Windows: `%APPDATA%\flowlocal\config.toml`
- macOS: `~/Library/Application Support/flowlocal/config.toml`
- Linux: `~/.config/flowlocal/config.toml`

You can change the hotkey, the microphone, the model (`base.en` is fastest; see below), the language, how text is delivered (`clipboard`, the default; `paste` to paste it automatically; or `type`) and, for the last two, whether the clipboard is restored afterwards. Choose *Reload settings* after editing.

### Improving accuracy

- `local_model` can be `base.en` (faster), `small.en` (default), `medium.en` or `large-v3-turbo`. Try them on your own voice; bigger is not automatically better for short dictation.
- `vocabulary` biases the model toward names and jargon you use. `[replacements]` always rewrites words that are consistently misheard.
- To measure your own accuracy, run `python tools/accuracy_test.py record`, read the sample sentences aloud, then `python tools/accuracy_test.py run` to compare models and settings on your voice.

## Privacy

Transcription and the built-in cleanup (removing "um" and "uh", capitalizing, adding a final period) happen on your machine. The only network traffic is the one-time model download and any API keys you add yourself. Copy `.env.example` to `.env` if you want to use a free [Groq](https://console.groq.com) key for smarter cleanup or cloud transcription.

## Troubleshooting

- **Nothing is copied:** check the OS microphone permission and read `flowlocal.log` in the settings folder.
- **Doesn't work in an admin window (Windows):** keyboard hooks can't see elevated apps. Run flowlocal as administrator for those.
- **A terminal pastes with Ctrl+Shift+V:** use that to paste. With `insert = "paste"`, switch to `"type"` instead.
- **Updating from an older version:** your settings file keeps its old value. Set `insert = "clipboard"` to get copy-only.
- **Antivirus warning:** a global keyboard hook looks like a keylogger to some scanners. The source is about 1,200 lines, so you can read it.
- **Too slow on an older machine:** set `local_model = "base.en"`.
- **Linux:** needs an X11 session. Wayland blocks global hotkeys. On GNOME, install the AppIndicator extension to see the tray icon.
- The clipboard is only restored when it held plain text.

## Development

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt   # Windows: .venv\Scripts\pip
python -m pytest
python run.py
```

`docs/make_demo.py` regenerates the demo animation. It's an illustration, not a screen recording.

## License

MIT
