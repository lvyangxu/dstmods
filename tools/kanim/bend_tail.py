"""
尾巴弯曲变形：把尾巴图沿长度方向做抛物线弯曲（越靠尾尖偏移越大），
让"整根刚性旋转"变成有弧度的摆动。

用法：
    python tools/kanim/bend_tail.py <in.png> <out.png> <pivot_x> <pivot_y> <bend_deg>
"""

import math
import sys

import numpy as np
from PIL import Image


def bend(img, pivot, bend_deg, steps=48):
    """绕 pivot 旋转 bend_deg（尾部逐步加大），模拟柔软弯曲。"""
    w, h = img.size
    arr = np.asarray(img).astype(np.float32)
    px, py = pivot[0] * w, pivot[1] * h
    out = np.zeros_like(arr)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx - px
    dy = yy - py
    # 距离 pivot 归一化（0..1），越远弯曲越大
    dist = np.sqrt(dx * dx + dy * dy)
    maxd = max(1.0, float(dist.max()))
    t = np.clip(dist / maxd, 0, 1)

    ang = np.radians(bend_deg) * (t ** 2) * 2.0
    ca, sa = np.cos(-ang), np.sin(-ang)

    src_x = px + dx * ca - dy * sa
    src_y = py + dx * sa + dy * ca
    sx = np.clip(np.round(src_x).astype(np.int32), 0, w - 1)
    sy = np.clip(np.round(src_y).astype(np.int32), 0, h - 1)

    for c in range(4):
        out[..., c] = arr[sy, sx, c]
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def main():
    if len(sys.argv) < 6:
        print(__doc__)
        return
    src, dst = sys.argv[1], sys.argv[2]
    pivot = (float(sys.argv[3]), float(sys.argv[4]))
    bend_deg = float(sys.argv[5])
    img = Image.open(src).convert("RGBA")
    out = bend(img, pivot, bend_deg)
    out.save(dst)
    print("ok", dst, out.size, "bend", bend_deg)


if __name__ == "__main__":
    main()
