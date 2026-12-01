"""Renders docs/demo.gif (an illustration of the flow, drawn with Pillow)."""
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 900, 480, 15
F = "C:/Windows/Fonts/"
def font(n, s): return ImageFont.truetype(F + n, s)
big, mid, small, bold = font("segoeui.ttf", 26), font("segoeui.ttf", 16), font("segoeui.ttf", 14), font("segoeuib.ttf", 15)
TEXT = ["Hey team, the demo is moved to Thursday at 3 PM.", "Please send me your slides by Wednesday."]
FULL = " ".join(TEXT)

def frame(t):
    im = Image.new("RGB", (W, H), "#0f1117")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((60, 30, 840, 330), 14, fill="#1b1e27", outline="#2d3140")
    d.line((60, 68, 840, 68), fill="#2d3140")
    for i in range(3): d.ellipse((78 + i * 18, 43, 90 + i * 18, 55), fill="#444a5a")
    d.text((140, 41), "Notes — works in any app", font=small, fill="#8a90a2")
    # timeline (seconds)
    hold0, hold1, trans1, clean1 = 1.5, 6.0, 8.0, 9.5   # key down / release / transcribed / copied
    paste = 11.5  # user presses Ctrl+V
    typed = len(FULL) if t >= paste else 0   # paste is instant, not typed
    shown = FULL[:typed]
    line1 = shown[:len(TEXT[0])]; line2 = shown[len(TEXT[0]) + 1:]
    d.text((92, 100), line1, font=big, fill="#e8eaf0")
    d.text((92, 140), line2, font=big, fill="#e8eaf0")
    cur_line = 0 if typed <= len(TEXT[0]) else 1
    cx = 92 + d.textlength(line1 if cur_line == 0 else line2, font=big)
    if typed and int(t * 2) % 2 == 0: d.rectangle((cx + 2, 100 + 40 * cur_line, cx + 4, 130 + 40 * cur_line), fill="#4da3ff")
    # caption + key
    down = hold0 <= t < hold1
    if t < hold0: cap = "Hold Right Ctrl, talk, release."
    elif t < hold1: cap = "Talk normally…  “um, hey team, the demo is moved to Thursday…”"
    elif t < trans1: cap = "Released. Transcribing on your PC with faster-whisper — nothing is uploaded."
    elif t < clean1: cap = "Removing “um”s, fixing punctuation and capitals…"
    elif t < paste: cap = "Copied to your clipboard. Press Ctrl+V to paste."
    else: cap = "Pasted with Ctrl+V. Done!"
    d.text((60, 400), cap, font=mid, fill="#aab0c0")
    ky = 372 + (3 if down else 0)
    d.rounded_rectangle((716, 366, 840, 404), 8, fill="#11131a")
    d.rounded_rectangle((716, ky - 6, 840, ky + 28 - 6 + 6), 8, fill="#4da3ff" if down else "#2a2e3b")
    d.text((778, ky + 11), "Right Ctrl", font=bold, fill="white" if down else "#aab0c0", anchor="mm")
    # pill
    label = None
    if hold0 <= t < hold1: label, col = "Listening — release to send", "#ff4d4f"
    elif hold1 <= t < trans1: label, col = "Transcribing…", "#4da3ff"
    elif trans1 <= t < clean1: label, col = "Cleaning up…", "#4da3ff"
    elif clean1 <= t < paste: label, col = "Copied to clipboard — Ctrl+V to paste", "#4da3ff"
    if label:
        d.rounded_rectangle((290, 430, 610, 470), 20, fill="#1c1c1e", outline="#2d3140")
        if col != "#ff4d4f" or int(t * 2) % 2 == 0: d.ellipse((306, 444, 318, 456), fill=col)
        d.text((328, 450), label, font=small, fill="white", anchor="lm")
    return im

total = 11.5 + 3.5
frames = [frame(i / FPS) for i in range(int(total * FPS))]
frames[0].save("docs/demo.gif", save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0, optimize=True)
print(len(frames), "frames")
