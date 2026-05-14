"""
Auto-clicker - template matching + color verification → คลิกเมื่อเจอปุ่ม

วิธีใช้:
    python autoclick.py            # โหมดปกติ
    python autoclick.py --verbose  # โหมด debug (พิมพ์ score ทุกๆ scan)

Hotkeys:
    F8  = toggle start/stop scan
    F9  = quit
    F10 = snapshot (เซฟภาพ + วงกรอบที่เจอ + log score)
    F11 = test click ที่ตำแหน่ง reel_ready ล่าสุด (ทดสอบว่าเกมรับ click ไหม)
"""
import sys
import json
import time
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np
import mss
import pyautogui
import pydirectinput
from pynput import keyboard

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.0
pydirectinput.PAUSE = 0.0

ROOT = Path(__file__).parent
CONFIG_FILE = ROOT / "config.json"
TEMPLATES_DIR = ROOT / "templates"

VERBOSE = "--verbose" in sys.argv or "-v" in sys.argv


@dataclass
class ColorCheck:
    hsv_min: tuple
    hsv_max: tuple
    min_ratio: float


@dataclass
class ButtonRule:
    name: str
    template: np.ndarray
    scales: list
    threshold: float
    cooldown_ms: int
    click_offset: tuple
    click_type: str
    roi: Optional[tuple] = None
    color_check: Optional[ColorCheck] = None
    last_fired: float = 0.0
    last_log: float = 0.0
    last_loc: Optional[tuple] = None


def load_config():
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    default_scales = cfg.get("scales", [1.0])
    rules: list[ButtonRule] = []
    for b in cfg["buttons"]:
        if not b.get("enabled", True):
            continue
        path = TEMPLATES_DIR / b["template"]
        if not path.exists():
            print(f"[WARN] ไม่พบ template: {path}  → ข้าม")
            continue
        tpl = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if tpl is None:
            print(f"[WARN] อ่านไม่ได้: {path}  → ข้าม")
            continue

        crop = float(b.get("center_crop", 1.0))
        if 0.1 < crop < 1.0:
            h, w = tpl.shape[:2]
            nh, nw = int(h * crop), int(w * crop)
            y0, x0 = (h - nh) // 2, (w - nw) // 2
            tpl = tpl[y0:y0 + nh, x0:x0 + nw]

        cc = None
        if "color_check" in b:
            c = b["color_check"]
            cc = ColorCheck(
                hsv_min=tuple(c["hsv_min"]),
                hsv_max=tuple(c["hsv_max"]),
                min_ratio=float(c.get("min_ratio", 0.2)),
            )

        roi = tuple(b["roi"]) if "roi" in b else None

        rules.append(ButtonRule(
            name=b["name"],
            template=tpl,
            scales=b.get("scales", default_scales),
            threshold=b.get("threshold", cfg.get("default_threshold", 0.85)),
            cooldown_ms=b.get("cooldown_ms", cfg.get("default_cooldown_ms", 1000)),
            click_offset=tuple(b.get("click_offset", [0, 0])),
            click_type=b.get("click_type", cfg.get("click_button", "left")),
            roi=roi,
            color_check=cc,
        ))
    return cfg, rules


def grab_screen(sct):
    mon = sct.monitors[1]
    img = np.array(sct.grab(mon))
    return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)


def color_ratio(region_bgr, cc: ColorCheck) -> float:
    hsv = cv2.cvtColor(region_bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(cc.hsv_min), np.array(cc.hsv_max))
    return float(mask.mean()) / 255.0


def best_match(screen, rule: ButtonRule):
    """Return (score, loc, w, h). loc is in SCREEN coords (ROI offset added)."""
    best = (-1.0, None, 0, 0)
    sh, sw = screen.shape[:2]

    if rule.roi is not None:
        rx, ry, rw, rh = rule.roi
        rx = max(0, min(rx, sw - 1))
        ry = max(0, min(ry, sh - 1))
        rw = min(rw, sw - rx)
        rh = min(rh, sh - ry)
        search_img = screen[ry:ry + rh, rx:rx + rw]
        offset = (rx, ry)
    else:
        search_img = screen
        offset = (0, 0)

    Sh, Sw = search_img.shape[:2]

    for scale in rule.scales:
        nw = int(rule.template.shape[1] * scale)
        nh = int(rule.template.shape[0] * scale)
        if nw < 10 or nh < 10 or nw > Sw or nh > Sh:
            continue
        if scale == 1.0:
            tpl = rule.template
        else:
            interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
            tpl = cv2.resize(rule.template, (nw, nh), interpolation=interp)
        res = cv2.matchTemplate(search_img, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        if score > best[0]:
            best = (score, (loc[0] + offset[0], loc[1] + offset[1]), nw, nh)
    return best


def do_click(x: int, y: int, click_type: str, method: str):
    if method == "directinput":
        pydirectinput.moveTo(x, y)
        time.sleep(0.02)
        if click_type == "right":
            pydirectinput.rightClick(x, y)
        elif click_type == "double":
            pydirectinput.click(x, y)
            time.sleep(0.05)
            pydirectinput.click(x, y)
        else:
            pydirectinput.click(x, y)
    else:
        if click_type == "right":
            pyautogui.rightClick(x, y)
        elif click_type == "double":
            pyautogui.doubleClick(x, y)
        else:
            pyautogui.click(x, y)


def find_and_click(screen, rule: ButtonRule, monitor_origin, click_method: str):
    score, loc, w, h = best_match(screen, rule)
    if loc is None:
        return False

    now_ms = time.time() * 1000

    if VERBOSE and (now_ms - rule.last_log) > 500:
        rule.last_log = now_ms
        print(f"  [scan] {rule.name}: score={score:.3f}  (th={rule.threshold})")

    if score < rule.threshold:
        return False

    region = screen[loc[1]:loc[1] + h, loc[0]:loc[0] + w]
    if rule.color_check is not None:
        ratio = color_ratio(region, rule.color_check)
        if ratio < rule.color_check.min_ratio:
            if VERBOSE:
                print(f"  [skip] {rule.name}: color={ratio:.2f} < {rule.color_check.min_ratio}")
            return False
        color_info = f"  color={ratio:.2f}"
    else:
        color_info = ""

    cx = loc[0] + w // 2 + rule.click_offset[0] + monitor_origin[0]
    cy = loc[1] + h // 2 + rule.click_offset[1] + monitor_origin[1]
    rule.last_loc = (cx, cy)

    if now_ms - rule.last_fired < rule.cooldown_ms:
        if VERBOSE and (now_ms - rule.last_log) > 500:
            remain = (rule.cooldown_ms - (now_ms - rule.last_fired)) / 1000
            print(f"  [cd] {rule.name} READY but cooldown blocks {remain:.1f}s remaining")
        return False
    rule.last_fired = now_ms

    print(f"[HIT] {rule.name}  score={score:.3f}{color_info}  → click ({cx},{cy}) via {click_method}")
    do_click(cx, cy, rule.click_type, click_method)
    return True


class Controller:
    def __init__(self):
        self.cfg, self.rules = load_config()
        self.click_method = self.cfg.get("click_method", "directinput")
        self.running = False
        self.quit = False
        self.snapshot_request = False
        self.test_click_request = False
        print(f"โหลด {len(self.rules)} rules  | click_method={self.click_method}")
        for r in self.rules:
            extra = "  + color" if r.color_check else ""
            roi_info = f"  roi={r.roi}" if r.roi else ""
            print(f"  - {r.name}  tpl={r.template.shape[1]}x{r.template.shape[0]}  th={r.threshold}  cd={r.cooldown_ms}ms{roi_info}{extra}")

    def on_press(self, key):
        if key == keyboard.Key.f8:
            self.running = not self.running
            print(f"\n{'>> START' if self.running else '>> PAUSE'}\n")
        elif key == keyboard.Key.f9:
            print("\n>> QUIT")
            self.quit = True
            return False
        elif key == keyboard.Key.f10:
            self.snapshot_request = True
            print(">> SNAPSHOT requested")
        elif key == keyboard.Key.f11:
            self.test_click_request = True
            print(">> TEST CLICK requested")

    def _handle_test_click(self):
        target = None
        for r in self.rules:
            if r.name == "reel_ready" and r.last_loc:
                target = r.last_loc
                break
        if not target:
            for r in self.rules:
                if r.last_loc:
                    target = r.last_loc
                    break
        if not target:
            print("  ยังไม่มีตำแหน่งที่เคยเจอ — กด F10 (snapshot) ตอนเห็นปุ่มก่อน")
            return
        x, y = target
        print(f"  ทดสอบคลิก ({x},{y}) ด้วย {self.click_method}")
        do_click(x, y, "left", self.click_method)

    def loop(self):
        interval = self.cfg.get("scan_interval_ms", 80) / 1000.0
        with mss.mss() as sct:
            mon = sct.monitors[1]
            origin = (mon["left"], mon["top"])
            print(f"จอที่สแกน: {mon['width']}x{mon['height']} @ ({mon['left']},{mon['top']})")
            while not self.quit:
                if self.test_click_request:
                    self.test_click_request = False
                    self._handle_test_click()
                if not self.running and not self.snapshot_request:
                    time.sleep(0.05)
                    continue
                t0 = time.time()
                screen = grab_screen(sct)
                if self.snapshot_request:
                    self.snapshot_request = False
                    self._save_snapshot(screen)
                if self.running:
                    for rule in self.rules:
                        if find_and_click(screen, rule, origin, self.click_method):
                            break
                elapsed = time.time() - t0
                if VERBOSE and elapsed > 0.1:
                    print(f"  [perf] scan took {elapsed*1000:.0f}ms")
                wait = interval - elapsed
                if wait > 0:
                    time.sleep(wait)

    def _save_snapshot(self, screen):
        annotated = screen.copy()
        colors = [(0, 255, 0), (255, 100, 0), (0, 100, 255), (200, 0, 200)]
        print("\n=== SNAPSHOT ===")
        for idx, rule in enumerate(self.rules):
            score, loc, w, h = best_match(screen, rule)
            if loc is None:
                continue
            region = screen[loc[1]:loc[1] + h, loc[0]:loc[0] + w]
            cratio = None
            if rule.color_check is not None:
                cratio = color_ratio(region, rule.color_check)
            color = colors[idx % len(colors)]
            cv2.rectangle(annotated, loc, (loc[0] + w, loc[1] + h), color, 3)
            label = f"{rule.name} {score:.2f}"
            if cratio is not None:
                label += f" g={cratio*100:.0f}%"
            cv2.putText(annotated, label, (loc[0], max(loc[1] - 8, 16)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            cstr = f" green={cratio*100:.1f}%" if cratio is not None else ""
            pass_th = "PASS" if score >= rule.threshold else "fail"
            print(f"  {rule.name}: score={score:.3f} [{pass_th}] @ ({loc[0]},{loc[1]}) size {w}x{h}{cstr}")
            cx = loc[0] + w // 2
            cy = loc[1] + h // 2
            rule.last_loc = (cx, cy)
        out = ROOT / "snapshot.png"
        cv2.imwrite(str(out), annotated)
        print(f"  saved → {out}\n")


def main():
    if not CONFIG_FILE.exists():
        print("ไม่พบ config.json")
        return
    ctl = Controller()
    listener = keyboard.Listener(on_press=ctl.on_press)
    listener.start()
    mode = " (VERBOSE)" if VERBOSE else ""
    print(f"\n=== Auto-Click พร้อมใช้งาน{mode} ===")
    print("F8 = เริ่ม/หยุด   F9 = ออก   F10 = snapshot   F11 = test click")
    print("(เลื่อนเมาส์ไปมุมบนซ้ายเพื่อ failsafe หยุด)\n")
    try:
        ctl.loop()
    except KeyboardInterrupt:
        pass
    finally:
        listener.stop()


if __name__ == "__main__":
    main()
