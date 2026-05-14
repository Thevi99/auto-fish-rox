"""
Capture tool - ลากเมาส์เลือกพื้นที่บนหน้าจอ → save เป็น PNG ลงโฟลเดอร์ templates/

วิธีใช้:
    python capture.py <ชื่อปุ่ม>

ตัวอย่าง:
    python capture.py start_button
    python capture.py confirm

กด ESC เพื่อยกเลิก
"""
import sys
import tkinter as tk
from pathlib import Path
import mss
from PIL import Image

TEMPLATES_DIR = Path(__file__).parent / "templates"
TEMPLATES_DIR.mkdir(exist_ok=True)


class RegionSelector:
    def __init__(self, name: str):
        self.name = name
        self.start = None
        self.end = None
        self.rect_id = None

        self.root = tk.Tk()
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-alpha", 0.3)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="black")
        self.root.config(cursor="cross")

        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.root.bind("<Escape>", lambda _e: self.cancel())

        hint = self.canvas.create_text(
            self.root.winfo_screenwidth() // 2,
            40,
            text=f"ลากเมาส์เลือกพื้นที่ปุ่ม '{name}'  |  ESC เพื่อยกเลิก",
            fill="white",
            font=("Segoe UI", 20, "bold"),
        )
        self._hint = hint
        self.cancelled = False

    def on_press(self, event):
        self.start = (event.x_root, event.y_root)
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y, outline="lime", width=2
        )

    def on_drag(self, event):
        if not self.rect_id or not self.start:
            return
        sx = self.start[0] - self.root.winfo_rootx()
        sy = self.start[1] - self.root.winfo_rooty()
        self.canvas.coords(self.rect_id, sx, sy, event.x, event.y)

    def on_release(self, event):
        self.end = (event.x_root, event.y_root)
        self.root.after(50, self.root.destroy)

    def cancel(self):
        self.cancelled = True
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        if self.cancelled or not (self.start and self.end):
            return None
        x1, y1 = self.start
        x2, y2 = self.end
        left, top = min(x1, x2), min(y1, y2)
        right, bottom = max(x1, x2), max(y1, y2)
        w, h = right - left, bottom - top
        if w < 5 or h < 5:
            return None
        return left, top, w, h


def capture(name: str):
    selector = RegionSelector(name)
    region = selector.run()
    if not region:
        print("ยกเลิก / พื้นที่เล็กเกินไป")
        return

    left, top, w, h = region
    with mss.mss() as sct:
        shot = sct.grab({"left": left, "top": top, "width": w, "height": h})
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    out = TEMPLATES_DIR / f"{name}.png"
    img.save(out)
    print(f"OK: {out}  ({w}x{h} @ {left},{top})")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python capture.py <button_name>")
        sys.exit(1)
    capture(sys.argv[1])
