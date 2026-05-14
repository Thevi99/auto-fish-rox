"""
Test detection logic - ใช้ภาพที่ user ให้มาเทสว่า rules ทำงานถูกไหม

จำลอง: เอา template มา match กับภาพ "ตัวเอง" และ "ภาพคนละ state"
- reel_ready vs ภาพ reel_ready  → ควร HIT
- reel_ready vs ภาพ reel_waiting → ควร MISS (เพราะสีไม่เขียว)
- reel_ready vs ภาพ cast         → ควร MISS
"""
import json
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).parent
TEMPLATES = ROOT / "templates"


def color_ratio(region_bgr, hsv_min, hsv_max):
    hsv = cv2.cvtColor(region_bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(hsv_min), np.array(hsv_max))
    return float(mask.mean()) / 255.0


def test_rule(rule, target_path):
    tpl = cv2.imread(str(TEMPLATES / rule["template"]), cv2.IMREAD_COLOR)
    tgt = cv2.imread(str(target_path), cv2.IMREAD_COLOR)
    if tpl is None or tgt is None:
        return None, None, None
    th, tw = tpl.shape[:2]
    Th, Tw = tgt.shape[:2]
    if th > Th or tw > Tw:
        # template ใหญ่กว่า target → ใช้ target = template เอง
        if th == Th and tw == Tw:
            score = 1.0 if np.array_equal(tpl, tgt) else 0.99
            region = tgt
        else:
            return None, None, None
    else:
        res = cv2.matchTemplate(tgt, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        x, y = loc
        region = tgt[y:y + th, x:x + tw]

    cratio = None
    if "color_check" in rule:
        cc = rule["color_check"]
        cratio = color_ratio(region, cc["hsv_min"], cc["hsv_max"])

    passes = score >= rule["threshold"]
    if cratio is not None:
        passes = passes and cratio >= rule["color_check"]["min_ratio"]
    return score, cratio, passes


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    images = {
        "cast":          TEMPLATES / "cast.png",
        "reel_ready":    TEMPLATES / "reel_ready.png",
        "reel_waiting":  TEMPLATES / "reel_waiting.png",
    }

    print(f"{'rule':<14} {'target':<14} {'score':>7} {'green%':>7}  result")
    print("-" * 60)
    for rule in cfg["buttons"]:
        for tgt_name, tgt_path in images.items():
            score, cratio, passes = test_rule(rule, tgt_path)
            if score is None:
                print(f"{rule['name']:<14} {tgt_name:<14}  (skip)")
                continue
            cstr = f"{cratio*100:6.1f}%" if cratio is not None else "   -  "
            mark = "HIT " if passes else "miss"
            print(f"{rule['name']:<14} {tgt_name:<14} {score:>7.3f} {cstr:>7}  {mark}")
        print()


if __name__ == "__main__":
    main()
