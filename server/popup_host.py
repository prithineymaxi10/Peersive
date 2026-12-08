"""Peersive on-screen popup host."""
from __future__ import annotations

import json
import os
import queue
import sys
import threading

try:
    import tkinter as tk
except Exception as exc:                                   # pragma: no cover - depends on the machine
    print(f"error: tkinter is not available ({exc})", flush=True)
    sys.exit(3)

TONES = {
    "block": "#F0603A", "limit": "#F5A524", "good": "#22C55E", "water": "#38BDF8", "info": "#7C83FF", "rest": "#2DD4BF",
}
BG, FG, MUTED = "#0F172A", "#F8FAFC", "#B6C2D6"
WIDTH, GAP = 340, 12


def _dpi_aware() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def _load_image(path: str, box=(96, 72)):
    """A thumbnail as a Tk image, or None. Uses Pillow when present (any format), else Tk's PNG/GIF support."""
    if not path or not os.path.exists(path):
        return None
    try:
        from PIL import Image, ImageTk
        im = Image.open(path).convert("RGBA")
        im.thumbnail(box)
        return ImageTk.PhotoImage(im)
    except Exception:
        pass
    try:
        img = tk.PhotoImage(file=path)
        k = max(1, -(-img.width() // box[0]), -(-img.height() // box[1]))
        return img.subsample(k, k) if k > 1 else img
    except Exception:
        return None


class Popups:
    def __init__(self, root: "tk.Tk") -> None:
        self.root, self.active = root, []

    def show(self, item: dict) -> None:
        try:
            self._build(item)
        except Exception as exc:
            print(f"warn: popup failed: {exc}", flush=True)

    def _build(self, item: dict) -> None:
        accent = TONES.get(item.get("tone"), TONES["info"])
        seconds = int(item.get("seconds") or 0)
        duration = int(item.get("duration") or (max(seconds, 4) * 1000 + 2500))
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except Exception:
            pass
        try:
            win.attributes("-alpha", 0.0)
        except Exception:
            pass
        win.configure(bg=accent)
        card = tk.Frame(win, bg=BG)
        card.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Frame(card, bg=accent, width=6).pack(side="left", fill="y")
        body = tk.Frame(card, bg=BG, padx=14, pady=12)
        body.pack(side="left", fill="both", expand=True)

        photo = _load_image(item.get("image") or "")
        if photo is not None:
            lbl = tk.Label(card, image=photo, bg=BG)
            lbl.image = photo
            lbl.pack(side="right", padx=(0, 14), pady=12)

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=item.get("title") or "Peersive", bg=BG, fg=FG, font=("Segoe UI", 11, "bold"), anchor="w",
                 justify="left", wraplength=WIDTH - 130).pack(side="left", anchor="w")
        if item.get("message"):
            tk.Label(body, text=item["message"], bg=BG, fg=MUTED, font=("Segoe UI", 10), anchor="w", justify="left",
                     wraplength=WIDTH - 130 if photo is not None else WIDTH - 70).pack(anchor="w", pady=(3, 0))
        if item.get("sub"):
            tk.Label(body, text=item["sub"], bg=BG, fg=accent, font=("Segoe UI", 10, "bold"), anchor="w",
                     justify="left", wraplength=WIDTH - 70).pack(anchor="w", pady=(5, 0))

        count_lbl = None
        bar = tk.Canvas(body, height=4, bg="#1E293B", highlightthickness=0, bd=0)
        bar.pack(fill="x", pady=(10, 0))
        fill = bar.create_rectangle(0, 0, 0, 4, fill=accent, width=0)
        if seconds:
            count_lbl = tk.Label(body, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w")
            count_lbl.pack(anchor="w", pady=(4, 0))

        state = {"closed": False}

        def close(_e=None) -> None:
            if state["closed"]:
                return
            state["closed"] = True
            if win in self.active:
                self.active.remove(win)
            try:
                win.destroy()
            except Exception:
                pass
            self.layout()

        for w in (win, card, body, head):
            w.bind("<Button-1>", close)
        win.bind("<Escape>", close)

        total = seconds * 1000 if seconds else duration
        started = {"t": 0}

        def tick() -> None:
            if state["closed"]:
                return
            started["t"] += 100
            try:
                width = max(1, bar.winfo_width())
                done = min(1.0, started["t"] / total)
                bar.coords(fill, 0, 0, width * (1 - done), 4)
                if count_lbl is not None:
                    left = max(0, -(-(total - started["t"]) // 1000))
                    count_lbl.config(text=f"Closing in {left}s" if left else "Closing now")
            except Exception:
                return
            win.after(100, tick)

        self.active.append(win)
        self.layout()
        win.after(100, tick)
        win.after(duration, close)
        self._fade_in(win)

    def _fade_in(self, win, step: int = 0) -> None:
        try:
            win.attributes("-alpha", min(0.97, step * 0.2))
            if step < 5:
                win.after(25, lambda: self._fade_in(win, step + 1))
        except Exception:
            pass

    def layout(self) -> None:
        """Stack the cards up from the bottom-right corner, newest nearest the corner."""
        try:
            self.root.update_idletasks()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            y = sh - 70
            for win in reversed(self.active):
                win.update_idletasks()
                h = win.winfo_reqheight()
                w = max(WIDTH, win.winfo_reqwidth())
                y -= h
                win.geometry(f"{w}x{h}+{max(8, sw - w - 24)}+{max(8, y)}")
                win.lift()
                y -= GAP
        except Exception:
            pass


def main() -> int:
    _dpi_aware()
    try:
        root = tk.Tk()
        root.withdraw()
    except Exception as exc:
        print(f"error: cannot open a window ({exc})", flush=True)
        return 4
    inbox: "queue.Queue[dict | None]" = queue.Queue()

    def read() -> None:
        for line in sys.stdin:
            line = line.strip()
            if line:
                try:
                    inbox.put(json.loads(line))
                except ValueError:
                    pass
        inbox.put(None)

    threading.Thread(target=read, daemon=True).start()
    popups = Popups(root)

    def poll() -> None:
        try:
            while True:
                item = inbox.get_nowait()
                if item is None:
                    root.quit()
                    return
                popups.show(item)
        except queue.Empty:
            pass
        root.after(100, poll)

    root.after(100, poll)
    print("ready", flush=True)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
