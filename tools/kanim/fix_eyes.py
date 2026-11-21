"""
把眼睛改成圆瞳（夜晚版），保留原画的眼睛轮廓，只处理虹膜内部。

逐帧流程：
1. 检测该帧的琥珀色虹膜（圆心/半径/平均色）；
2. 只在该虹膜圆内，把深色像素（原来的竖瞳）用虹膜色填掉；
3. 在圆心画黑色圆瞳（半径 = 虹膜半径 × ratio）；
4. 加一个小白高光。
圆心逐帧检测（跟随眼眶），并对所有帧的圆心做中值平滑，避免抖动。

用法：
    python tools/kanim/fix_eyes.py <dir_in> <dir_out> [--ratio 0.5] [--mode round|slit]
"""

import os
import sys

import cv2
import numpy as np
from PIL import Image


def detect_irises(rgb, alpha):
    """返回 [(cx, cy, rad, iris_color)]，最多两个（左右眼）。"""
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    mask = ((r > 110) & (r - b > 45) & (g > 50) & (g < 210) & (alpha > 100)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    ys, xs = np.where(alpha > 100)
    if len(ys) == 0:
        return found
    top, bot = ys.min(), ys.max()
    head_bottom = top + (bot - top) * 0.55
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        w = stats[i, cv2.CC_STAT_WIDTH]
        h = stats[i, cv2.CC_STAT_HEIGHT]
        if area < 12 or w == 0 or h == 0:
            continue
        if not (0.35 <= w / h <= 2.8):
            continue
        rad = (w + h) / 4.0
        if not (1.5 <= rad <= 90.0):
            continue
        # 用包围盒中心（比质心稳），并且半径按包围盒算
        cx = stats[i, cv2.CC_STAT_LEFT] + w / 2.0
        cy = stats[i, cv2.CC_STAT_TOP] + h / 2.0
        rad = (w + h) / 4.0
        # 眼睛在身体上部：只排除明显偏下的（爪/肚子上的暖色）
        if cy > head_bottom + (bot - top) * 0.12:
            continue
        comp = labels == i
        col = tuple(int(v) for v in rgb[comp].mean(axis=0))
        found.append((float(cx), float(cy), float(rad), col))
    found.sort(key=lambda e: -e[2])   # 半径从大到小：真眼睛总比鼻子/杂斑大
    if len(found) >= 2:
        a, b = found[0], found[1]
        same_row = abs(a[1] - b[1]) <= max(a[2], b[2]) * 0.7
        apart = abs(a[0] - b[0]) >= max(a[2], b[2]) * 0.9
        if not (same_row and apart):
            return [a]          # 不是"一对眼睛"，只保留最上面那只（侧视）
        return [a, b]
    return found[:1]


def fix_frame(path_in, path_out, eyes_pos, ratio=0.5, mode="round"):
    im = Image.open(path_in).convert("RGBA")
    arr = np.asarray(im).copy()
    rgb = arr[..., :3]
    for (cx, cy, rad, col) in eyes_pos:
        # 1) 虹膜圆内的深色像素（原瞳孔）填成虹膜色
        mask = np.zeros(arr.shape[:2], np.uint8)
        cv2.circle(mask, (int(round(cx)), int(round(cy))), int(round(rad)), 255, -1)
        lum = rgb.astype(np.int16).mean(axis=2)
        dark = (mask > 0) & (lum < 95)
        arr[dark, 0] = col[0]
        arr[dark, 1] = col[1]
        arr[dark, 2] = col[2]
        # 2) 画瞳孔
        if mode == "slit":
            pw = max(1, int(round(rad * 0.22)))
            ph = max(2, int(round(rad * 0.85)))
            cv2.ellipse(arr, (int(cx), int(cy)), (pw, ph), 0, 0, 360,
                        (20, 18, 18, 255), -1, lineType=cv2.LINE_AA)
        else:
            pr = max(1.0, rad * ratio)
            cv2.circle(arr, (int(cx), int(cy)), int(round(pr)),
                       (20, 18, 18, 255), -1, lineType=cv2.LINE_AA)
            # 高光放在瞳孔左上边缘，小而克制
            hr = max(1, int(round(pr * 0.22)))
            cv2.circle(arr, (int(round(cx - pr * 0.5)), int(round(cy - pr * 0.5))), hr,
                       (240, 236, 230, 255), -1, lineType=cv2.LINE_AA)
    Image.fromarray(arr, "RGBA").save(path_out)


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        return
    src_dir, dst_dir = args[0], args[1]
    ratio = float(args[args.index("--ratio") + 1]) if "--ratio" in args else 0.5
    mode = args[args.index("--mode") + 1] if "--mode" in args else "round"

    files = sorted(f for f in os.listdir(src_dir) if f.lower().endswith(".png"))
    if not files:
        print("no png")
        return
    os.makedirs(dst_dir, exist_ok=True)

    per_frame = []
    for f in files:
        arr = np.asarray(Image.open(os.path.join(src_dir, f)).convert("RGBA"))
        per_frame.append(detect_irises(arr[..., :3], arr[..., 3]))
        print(" ", f, "eyes:", len(per_frame[-1]))

    # 眼睛数量以第一帧为准；每只眼的位置取各帧中值（跟随但有平滑）
    n_eyes = len(per_frame[0]) if per_frame else 0
    if n_eyes == 0:
        for f in files:
            Image.open(os.path.join(src_dir, f)).save(os.path.join(dst_dir, f))
        print("未检测到眼睛，原样输出")
        return

    smoothed = []
    for ei in range(n_eyes):
        cxs, cys, rads = [], [], []
        for fe in per_frame:
            if len(fe) > ei:
                cxs.append(fe[ei][0]); cys.append(fe[ei][1]); rads.append(fe[ei][2])
        if not cxs:
            cxs = [per_frame[0][ei][0]]; cys = [per_frame[0][ei][1]]; rads = [per_frame[0][ei][2]]
        smoothed.append((float(np.median(cxs)), float(np.median(cys)), float(np.median(rads)),
                         per_frame[0][ei][3]))

    # 逐帧使用该帧自身检测到的位置（跟随动画），偏离中值过远则回退到中值
    for f in files:
        arr = np.asarray(Image.open(os.path.join(src_dir, f)).convert("RGBA"))
        det = detect_irises(arr[..., :3], arr[..., 3])
        use = []
        for ei, (mx, my, mr, col) in enumerate(smoothed):
            cand = None
            if len(det) > ei:
                cx, cy, rad, ccol = det[ei]
                if abs(cx - mx) <= mr * 0.9 and abs(cy - my) <= mr * 0.9:
                    cand = (cx, cy, rad, ccol)
            use.append(cand if cand is not None else (mx, my, mr, col))
        fix_frame(os.path.join(src_dir, f), os.path.join(dst_dir, f), use, ratio, mode)
    print(f"done {len(files)} frames -> {dst_dir} (mode={mode}, ratio={ratio})")


if __name__ == "__main__":
    main()
