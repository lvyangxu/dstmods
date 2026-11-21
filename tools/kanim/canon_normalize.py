"""
按"参考面板"统一多张帧带的尺寸（保证不同动画比例一致）。

每张帧带第 1 格是标准姿势（canon），用它当比例尺：
    放大系数 = 目标 canon 尺寸 / 本图 canon 尺寸
然后整张图所有格子用同一系数缩放 —— 于是不同图的动画帧天然同比例。

用法：
    python tools/kanim/canon_normalize.py <sheet.png> <panels> <out_dir> <prefix> \
        [--canon-torso 100] [--canon-file ref.txt]

首次运行不带 --canon-file 时，会输出 canon 尺寸到 <out_dir>/../_canon.txt
"""

import os
import sys
from collections import deque

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice_strip import cut_flood, keep_large_components  # noqa: E402
import cv2


def keep_largest(im):
    """只保留最大的一块（去掉画面里额外画的食物等）。"""
    a = np.asarray(im).copy()
    m = (a[..., 3] > 40).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 2:
        return im
    areas = [(stats[i, cv2.CC_STAT_AREA], i) for i in range(1, n)]
    areas.sort(reverse=True)
    biggest = areas[0][1]
    a[labels != biggest, 3] = 0
    return Image.fromarray(a, "RGBA")
from normalize_frames import torso_height, body_center, foot_center  # noqa: E402


def head_width(img):
    """canon 用：顶部 22% 条带的宽度（canon 是正面坐姿，头顶没有尾巴）。"""
    a = np.asarray(img)[:, :, 3] > 40
    h = a.shape[0]
    band = a[: max(1, int(h * 0.22)), :]
    ys, xs = np.where(band)
    return int(xs.max() - xs.min() + 1) if len(xs) else 1


def split_panels(img, expect):
    a = np.asarray(img.convert("RGB"))
    mask = a.astype(np.int16).min(axis=2) < 240
    h, w = mask.shape
    seen = np.zeros((h, w), bool)
    comps = []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if mask[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                q.append((ny, nx))
                if len(pts) > 8000:
                    ys = [p[0] for p in pts]
                    xs = [p[1] for p in pts]
                    comps.append((min(xs), min(ys), max(xs), max(ys)))
    comps.sort(key=lambda c: (c[1] // max(1, h // 3), c[0]))
    return comps[:expect]


def main():
    args = sys.argv[1:]
    if len(args) < 4:
        print(__doc__)
        return
    sheet_path, panels, out_dir, prefix = args[0], int(args[1]), args[2], args[3]
    canon_torso = float(args[args.index("--canon-torso") + 1]) if "--canon-torso" in args else 100.0
    canon_file = args[args.index("--canon-file") + 1] if "--canon-file" in args else None

    src = Image.open(sheet_path).convert("RGB")
    comps = split_panels(src, panels)
    if len(comps) < panels:
        print(f"警告：只找到 {len(comps)} 格（期望 {panels}）")

    parts = []
    for (x0, y0, x1, y1) in comps:
        pad = 8
        cell = src.crop((max(0, x0 - pad), max(0, y0 - pad), min(src.width, x1 + pad), min(src.height, y1 + pad)))
        part = keep_large_components(cut_flood(cell))
        part = keep_largest(part)
        bb = part.getbbox()
        if bb:
            part = part.crop(bb)
        parts.append(part)

    canon = parts[0]
    ct = head_width(canon)
    if canon_file and os.path.exists(canon_file):
        ref = float(open(canon_file).read().strip())
    else:
        ref = canon_torso
        os.makedirs(os.path.dirname(os.path.abspath(canon_file)) if canon_file else out_dir, exist_ok=True)
        if canon_file:
            open(canon_file, "w").write(str(int(round(ct))))
        ref = ct

    k = ref / max(1, ct)
    os.makedirs(out_dir, exist_ok=True)
    scaled = []
    for im in parts[1:]:
        nw, nh = max(1, int(round(im.width * k))), max(1, int(round(im.height * k)))
        scaled.append(im.resize((nw, nh), Image.LANCZOS))

    anchors = [foot_center(im) for im in scaled] if prefix in ("walk", "atk") else [body_center(im) for im in scaled]
    left = max(anchors)
    right = max(im.width - a for a, im in zip(anchors, scaled))
    canvas_w = int(left + right) + 8
    canvas_h = max(im.height for im in scaled) + 8

    for i, (im, a) in enumerate(zip(scaled, anchors)):
        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        canvas.alpha_composite(im, (int(round(left - a)), canvas_h - 4 - im.height))
        canvas.save(os.path.join(out_dir, f"{prefix}_{i}.png"))
    print(f"ok {len(scaled)} frames, canon head_w {ct} -> scaled by {k:.3f} (ref {ref}) -> {out_dir}")


if __name__ == "__main__":
    main()
