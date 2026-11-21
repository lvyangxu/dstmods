"""
统一一组动画帧的尺寸与位置（整只猫逐帧图专用）。

规则：
1. 裁到内容包围盒；
2. 按"躯干高度"（脚底到背线，视角无关）缩放，可用 --torso-ref 指定统一基准，
   这样同一角色不同动作的身体大小一致；
3. 水平锚点 = 身体列中位（尾巴/胡须不算）；
4. 脚底对齐。

用法：
    python tools/kanim/normalize_frames.py --out <dir> [--torso-ref 180] [--target-height 460] <png...>
"""

import os
import sys

import numpy as np
from PIL import Image


def content_bbox(img):
    a = np.asarray(img)[:, :, 3]
    ys, xs = np.where(a > 24)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def torso_height(img):
    """躯干高度：脚底到背线（从最宽行向上走到宽度跌破 75% 处）。"""
    a = np.asarray(img)[:, :, 3] > 40
    row = a.sum(axis=1)
    if row.max() == 0:
        return 1
    ys = np.where(row >= row.max() * 0.25)[0]
    bot = int(ys.max())
    yw = int(np.argmax(row))
    thr = row[yw] * 0.75
    y = yw
    while y - 1 >= 0 and row[y - 1] >= thr:
        y -= 1
    return max(1, bot - y)


def foot_center(img, frac=0.18):
    """脚底条带中心：最稳定的"猫站在哪"指标。"""
    a = np.asarray(img)[:, :, 3] > 40
    h = a.shape[0]
    band = a[max(0, int(h * (1.0 - frac))):, :]
    ys, xs = np.where(band)
    if len(xs) == 0:
        ys, xs = np.where(a)
    return float(xs.mean()) if len(xs) else a.shape[1] / 2.0


def body_center(img):
    """身体水平中心：列像素数达到最宽列 50% 的列的中位。"""
    a = np.asarray(img)[:, :, 3] > 40
    counts = a.sum(axis=0)
    if counts.max() == 0:
        return a.shape[1] / 2.0
    xs = np.where(counts >= counts.max() * 0.5)[0]
    return float(np.median(xs)) if len(xs) else a.shape[1] / 2.0


def main():
    args = sys.argv[1:]
    if "--out" not in args:
        print(__doc__)
        return
    out_dir = args[args.index("--out") + 1]
    torso_ref = float(args[args.index("--torso-ref") + 1]) if "--torso-ref" in args else None
    anchor = args[args.index("--anchor") + 1] if "--anchor" in args else "foot"
    target_h = int(args[args.index("--target-height") + 1]) if "--target-height" in args else None
    files = [a for a in args if a.lower().endswith(".png") and a != out_dir]
    if not files:
        raise SystemExit("需要若干 png")

    os.makedirs(out_dir, exist_ok=True)

    crops = []
    for p in files:
        im = Image.open(p).convert("RGBA")
        bb = content_bbox(im)
        if bb:
            im = im.crop(bb)
        crops.append((p, im))

    torsos = [torso_height(im) for _, im in crops]
    ref = torso_ref if torso_ref else float(np.median(torsos))
    scaled = []
    for (p, im), t in zip(crops, torsos):
        k = ref / max(1, t)
        nw, nh = max(1, int(round(im.width * k))), max(1, int(round(im.height * k)))
        scaled.append((p, im.resize((nw, nh), Image.LANCZOS)))

    if target_h and not torso_ref:
        med_h = float(np.median([im.height for _, im in scaled]))
        k2 = target_h / med_h
        scaled = [(p, im.resize((max(1, int(round(im.width * k2))), max(1, int(round(im.height * k2)))), Image.LANCZOS))
                  for p, im in scaled]

    if anchor == "body":
        anchors = [body_center(im) for _, im in scaled]
    else:
        anchors = [foot_center(im) for _, im in scaled]
    left = max(anchors)
    right = max(im.width - a for a, (_, im) in zip(anchors, scaled))
    canvas_w = int(left + right) + 8
    canvas_h = max(im.height for _, im in scaled) + 8

    for (p, im), a in zip(scaled, anchors):
        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        canvas.alpha_composite(im, (int(round(left - a)), canvas_h - 4 - im.height))
        canvas.save(os.path.join(out_dir, os.path.basename(p)))
    print(f"ok {len(scaled)} frames, torso_ref={ref:.0f}, canvas={canvas_w}x{canvas_h} -> {out_dir}")


if __name__ == "__main__":
    main()
