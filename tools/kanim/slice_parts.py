"""
把 3x2 的部件表切成 6 个独立部件（去白底、裁到内容）。

用法：
    python tools/kanim/slice_parts.py <parts.png> <out_dir>
输出：
    head_front.png / head_side.png / body_front.png / body_side.png / tail.png / legs.png
"""

import os
import sys

import numpy as np
from PIL import Image

NAMES = ["head_front", "head_side", "body_front", "body_side", "tail", "legs"]


def cut_white(img, thr=238):
    from collections import deque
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


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    src, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    im = Image.open(src).convert("RGB")
    W, H = im.size
    cw, ch = W // 3, H // 2
    for idx, name in enumerate(NAMES):
        col, row = idx % 3, idx // 3
        cell = im.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
        part = cut_white(cell)
        bb = part.getbbox()
        if bb is None:
            print("WARN empty part:", name)
            continue
        part = part.crop(bb)
        part.save(os.path.join(out_dir, name + ".png"))
        print(name, part.size)


if __name__ == "__main__":
    main()
