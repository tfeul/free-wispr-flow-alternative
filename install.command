#!/bin/bash
# macOS installer: double-click in Finder (right-click > Open the first time).
cd "$(dirname "$0")" || exit 1
echo
echo " flowlocal installer (free offline dictation)"
echo " ============================================"
echo
echo " WARNING: very little testing has been done on the Mac version."
echo " Problems? https://github.com/tfeul/free-wispr-flow-alternative/issues"
PY=$(command -v python3)
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3,10))'; then
  echo
  echo " Python 3.10+ is required. Install it from https://www.python.org/downloads/"
  echo " (or: brew install python), then run this again."
  read -rp "Press Enter to close" _; exit 1
fi
echo " [1/3] Creating environment..."
"$PY" -m venv .venv || { read -rp "Failed. Press Enter" _; exit 1; }
echo " [2/3] Installing packages (a few minutes)..."
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt || { read -rp "Failed. Press Enter" _; exit 1; }
cat > start.command <<EOS
#!/bin/bash
cd "\$(dirname "\$0")" && nohup .venv/bin/python run.py >/dev/null 2>&1 &
EOS
chmod +x start.command
[ "$(uname -m)" = "x86_64" ] && echo " (Intel Mac: edit local_model to \"base.en\" in the settings file if it feels slow.)"
echo " [3/3] Done. Starting flowlocal (look for the 🎙 in the menu bar)..."
echo
echo " macOS will ask for 3 permissions - allow them all, then restart flowlocal:"
echo "   System Settings > Privacy & Security > Microphone, Input Monitoring, Accessibility"
echo "   (enable the app you launched it from, e.g. Terminal)"
echo " Hold RIGHT OPTION, talk, release: text is copied. Cmd+V pastes it."
echo " First start downloads the speech model once (~500 MB)."
./start.command
read -rp "Press Enter to close" _
