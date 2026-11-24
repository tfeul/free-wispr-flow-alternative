"""Tiny floating status pill (tkinter, own thread, never takes focus)."""
import ctypes
import queue
import sys
import threading
import tkinter as tk

COLORS = {"hold": "#ff4d4f", "hands": "#ff9f1a", "busy": "#4da3ff"}
KEY = "#010101"  # transparent color key
W, H = 320, 40


class Pill:
    def __init__(self):
        self.q = queue.Queue()
        threading.Thread(target=self._loop, daemon=True).start()

    def show(self, text, kind="hold"):
        self.q.put((text, kind))

    def hide(self):
        self.q.put(None)

    def _loop(self):
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        if sys.platform == "win32":
            root.attributes("-transparentcolor", KEY)
        root.configure(bg=KEY)
        c = tk.Canvas(root, width=W, height=H, bg=KEY, highlightthickness=0)
        c.pack()
        bg = "#1c1c1e"
        c.create_oval(0, 0, H, H, fill=bg, outline=bg)
        c.create_oval(W - H, 0, W, H, fill=bg, outline=bg)
        c.create_rectangle(H // 2, 0, W - H // 2, H, fill=bg, outline=bg)
        dot = c.create_oval(16, 14, 28, 26, fill=COLORS["hold"], outline="")
        label = c.create_text(38, H // 2, anchor="w", fill="white",
                              font=("Segoe UI", 10), text="")
        root.geometry(f"{W}x{H}+{(root.winfo_screenwidth() - W) // 2}"
                      f"+{root.winfo_screenheight() - H - 70}")
        root.withdraw()
        st = {"visible": False, "styled": False, "blink": False, "on": True}

        def style():  # no-activate + tool window: never steals focus
            if sys.platform != "win32":
                return
            u = ctypes.windll.user32
            hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
            ex = u.GetWindowLongW(hwnd, -20)
            u.SetWindowLongW(hwnd, -20, ex | 0x08000000 | 0x80)

        def poll():
            try:
                while True:
                    item = self.q.get_nowait()
                    if item is None:
                        root.withdraw()
                        st["visible"] = False
                        continue
                    text, kind = item
                    c.itemconfig(label, text=text)
                    c.itemconfig(dot, fill=COLORS[kind], state="normal")
                    st["blink"] = kind != "busy"
                    if not st["visible"]:
                        root.deiconify()
                        st["visible"] = True
                        if not st["styled"]:
                            style()
                            st["styled"] = True
            except queue.Empty:
                pass
            root.after(60, poll)

        def blink():
            if st["visible"] and st["blink"]:
                st["on"] = not st["on"]
                c.itemconfig(dot, state="normal" if st["on"] else "hidden")
            else:
                c.itemconfig(dot, state="normal")
            root.after(500, blink)

        poll()
        blink()
        root.mainloop()
