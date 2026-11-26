#!/bin/bash
# Linux installer (X11 desktops). Run: bash install.sh
cd "$(dirname "$0")" || exit 1
echo "flowlocal installer (free offline dictation)"
echo "WARNING: very little testing has been done on the Linux version."
echo "Problems? https://github.com/tfeul/free-wispr-flow-alternative/issues"
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
  echo "NOTE: Wayland blocks global hotkeys. Log in with an 'X11/Xorg' session for flowlocal to work."
fi
PY=$(command -v python3)
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3,10))'; then
  echo "Python 3.10+ is required (sudo apt install python3 python3-venv python3-tk)."; exit 1
fi
MISSING=""
"$PY" -c 'import tkinter' 2>/dev/null || MISSING="$MISSING python3-tk"
command -v xclip >/dev/null || command -v xsel >/dev/null || MISSING="$MISSING xclip"
if [ -n "$MISSING" ]; then
  echo "Please install:$MISSING   (Debian/Ubuntu: sudo apt install$MISSING)"; exit 1
fi
"$PY" -m venv .venv || { echo "venv failed (sudo apt install python3-venv)"; exit 1; }
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt || exit 1
cat > start.sh <<'EOS'
#!/bin/bash
cd "$(dirname "$0")" && nohup .venv/bin/python run.py >/dev/null 2>&1 &
EOS
chmod +x start.sh
echo "Done. Starting flowlocal: hold RIGHT CTRL, talk, release. First start downloads the model (~500 MB)."
echo "Tray icon: on GNOME install the 'AppIndicator' extension to see it."
./start.sh
