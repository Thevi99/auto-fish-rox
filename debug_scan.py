"""
Debug scan - แคปหน้าจอครั้งเดียว แล้วลองหาทุก template ที่ scale หลายแบบ
บอกว่าเจอที่ไหน score เท่าไหร่ พร้อมเซฟภาพ debug ที่วงกรอบไว้

วิธีใช้:
    1. เปิดเกมไปยังหน้าที่มีปุ่มที่อยากให้หา
    2. รัน:  python debug_scan.py
    3. ดูผลใน console + ไฟล์ debug_result.png
"""
import json
import time
from pathlib import Path

import cv2
import numpy as np
import mss

ROOT = Path(__file__).parent
TEMPLATES = ROOT / "templates"
DEBUG_OUT = ROOT / "debug_result.png"

SCALES = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0]


def grab():
    with mss.mss() as sct:
        mon = sct.monitors[1]
        img = np.array(sct.grab(mon))
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR), mon


def best_match_multi_scale(screen, template):
    best = (-1.0, None, 1.0, template.shape[1], template.shape[0])
    sh, sw = screen.shape[:2]
    for scale in SCALES:
        nw = int(template.shape[1] * scale)
        nh = int(template.shape[0] * scale)
        if nw < 10 or nh < 10 or nw > sw or nh > sh:
            continue
        resized = cv2.resize(template, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
        res = cv2.matchTemplate(screen, resized, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        if score > best[0]:
            best = (score, loc, scale, nw, nh)
    return best


def main():
    print("กำลังเตรียมแคปหน้าจอใน 3 วินาที — สลับไปเปิดเกมเดี๋ยวนี้!")
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)

    screen, mon = grab()
    print(f"แคปแล้ว: {screen.shape[1]}x{screen.shape[0]} (monitor @ {mon['left']},{mon['top']})\n")

    annotated = screen.copy()
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

    print(f"{'template':<20} {'score':>7} {'scale':>6} {'size':>10} {'location':>13}")
    print("-" * 70)

    colors = [(0, 255, 0), (255, 100, 0), (0, 100, 255), (200, 0, 200)]
    for idx, rule in enumerate(cfg["buttons"]):
        tpl_path = TEMPLATES / rule["template"]
        tpl = cv2.imread(str(tpl_path), cv2.IMREAD_COLOR)
        if tpl is None:
            print(f"  [WARN] อ่าน {tpl_path} ไม่ได้")
            continue
        score, loc, scale, nw, nh = best_match_multi_scale(screen, tpl)
        if loc is None:
            print(f"  {rule['name']:<18}  ไม่สามารถ match ได้ (template ใหญ่กว่าจอ?)")
            continue
        threshold = rule.get("threshold", 0.85)
        mark = "HIT" if score >= threshold else "miss"
        print(f"  {rule['name']:<18} {score:>7.3f} {scale:>5.2f}x {nw:>4}x{nh:<4} ({loc[0]:>4},{loc[1]:>4})  {mark} (th={threshold})")

        color = colors[idx % len(colors)]
        cv2.rectangle(annotated, loc, (loc[0] + nw, loc[1] + nh), color, 3)
        cv2.putText(annotated, f"{rule['name']} {score:.2f}@{scale:.2f}x",
                    (loc[0], max(loc[1] - 8, 16)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, color, 2)

    cv2.imwrite(str(DEBUG_OUT), annotated)
    print(f"\nบันทึกภาพ debug → {DEBUG_OUT}")
    print("เปิดดู → จะเห็นกรอบสีตรงตำแหน่งที่เจอแต่ละ template")


if __name__ == "__main__":
    main()
