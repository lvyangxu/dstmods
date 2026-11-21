"""
把 AI 生成的横向帧带切成单帧：去背景、按内容裁切、统一画布（脚底对齐、水平居中）。

用法：
    python tools/kanim/slice_strip.py <strip.png> <cols> <out_dir> <prefix> [--rembg] [--pad 6]

说明：
    --rembg  用 u2net 抠图（对白底上的白毛更稳）；不加则用"边框连通白"的快速算法。
输出：
    <out_dir>/<prefix>_0.png ... 等大、透明背景、脚底对齐
"""

import os
import sys
from collections import deque

import numpy as np
import cv2
from PIL import Image

_SESS = None


def bbox_of_alpha(alpha, thr=24):
    ys, xs = np.where(alpha > thr)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def cut_flood(img, thr=238):
    """只去掉与边框连通的白色背景，保留猫身上的白毛。"""
    arr = np.asarray(img.convert("RGBA")).astype(np.float32)
    rgb = arr[..., :3]
    h, w = rgb.shape[:2]
    is_white = rgb.min(axis=2) >= thr

    bg = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_white[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if is_white[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and is_white[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(bg, 0.0, 1.0).astype(np.float32)
    pad = np.pad(bg, 1, constant_values=False)
    near = (~bg) & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:])
    alpha[near] = 0.5
    a3 = alpha[..., None]
    fg = np.clip((rgb - (1.0 - a3) * 255.0) / np.where(a3 > 0.02, a3, 1.0), 0, 255)
    return Image.fromarray(np.dstack([fg, alpha * 255.0]).astype(np.uint8), "RGBA")


def cut_rembg(img):
    global _SESS
    from rembg import new_session, remove
    if _SESS is None:
        _SESS = new_session("u2net")
    out = remove(img.convert("RGB"), session=_SESS)
    a = np.asarray(out).astype(np.float32)
    rgb = a[..., :3]
    alpha = np.clip((a[..., 3:4] / 255.0 - 0.25) / 0.6, 0.0, 1.0)
    # 边缘像素的 RGB 还混着白底：C = a*F + (1-a)*255，反解 F
    safe = np.where(alpha > 0.02, alpha, 1.0)
    fg = np.clip((rgb - (1.0 - alpha) * 255.0) / safe, 0, 255)
    # 抠图 mask 通常比角色大 1-3px，那圈是背景白：先把软边二值化，再向内蚀 2px
    alpha[..., 0] = np.where(alpha[..., 0] > 0.35, 1.0, 0.0)
    solid = (alpha[..., 0] > 0.5).astype(np.uint8)
    core = solid.copy()
    for _ in range(1):
        p = np.pad(core, 1, constant_values=0)
        core = (p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    alpha[..., 0] = np.where(core.astype(bool), alpha[..., 0], 0.0)
    return Image.fromarray(np.dstack([fg, alpha[..., 0] * 255.0]).astype(np.uint8), "RGBA")


def keep_large_components(im, ratio=0.02):
    """去掉远离主体的碎块（胡须断片、噪点）。"""
    a = np.asarray(im)
    mask = (a[..., 3] > 40).astype(np.uint8)
    if mask.sum() == 0:
        return im
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if n <= 1:
        return im
    areas = [(stats[i, cv2.CC_STAT_AREA], i) for i in range(1, n)]
    areas.sort(reverse=True)
    biggest = areas[0][0]
    out = a.copy()
    for area, idx in areas:
        if area < biggest * ratio:
            out[labels == idx, 3] = 0
    return Image.fromarray(out, "RGBA")


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return
    src, cols, out_dir, prefix = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    pad = int(sys.argv[sys.argv.index("--pad") + 1]) if "--pad" in sys.argv else 6
    use_rembg = "--rembg" in sys.argv

    os.makedirs(out_dir, exist_ok=True)
    strip = Image.open(src).convert("RGBA")
    W, H = strip.size
    cw = W // cols

    frames = []
    for i in range(cols):
        cell = strip.crop((i * cw, 0, (i + 1) * cw, H))
        cell = cut_rembg(cell) if use_rembg else cut_flood(cell)
        bb = bbox_of_alpha(np.asarray(cell)[:, :, 3])
        if bb is None:
            raise SystemExit(f"第 {i} 格是空的")
        frames.append(cell.crop(bb))

    max_w = max(f.width for f in frames) + pad * 2
    max_h = max(f.height for f in frames) + pad * 2
    for i, f in enumerate(frames):
        canvas = Image.new("RGBA", (max_w, max_h), (0, 0, 0, 0))
        f = keep_large_components(f)
        canvas.alpha_composite(f, ((max_w - f.width) // 2, max_h - f.height - pad))
        canvas.save(os.path.join(out_dir, f"{prefix}_{i}.png"))
    print(f"ok {cols} frames -> {out_dir}  canvas={max_w}x{max_h}")


if __name__ == "__main__":
    main()
