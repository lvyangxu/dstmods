"""
把一组 PNG 的色调统一到参考图（LAB 空间均值/方差匹配），用于不同批次生成的动画帧。

用法：
    python tools/kanim/match_tone.py <ref.png> <out_dir> <in1.png> <in2.png> ...
输出：
    <out_dir>/<原文件名>
"""

import os
import sys

import numpy as np
from PIL import Image


def rgb_to_lab(rgb):
    # rgb: float32 0..255
    r, g, b = rgb[..., 0] / 255.0, rgb[..., 1] / 255.0, rgb[..., 2] / 255.0
    def f(t):
        return np.where(t > 0.04045, ((t + 0.055) / 1.055) ** 2.4, t / 12.92)
    r, g, b = f(r), f(g), f(b)
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722) / 1.00000
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883
    def g_(t):
        return np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16.0 / 116.0)
    x, y, z = g_(x), g_(y), g_(z)
    L = 116 * y - 16
    a = 500 * (x - y)
    bb = 200 * (y - z)
    return np.stack([L, a, bb], axis=-1)


def lab_to_rgb(lab):
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    y = (L + 16) / 116
    x = y + a / 500
    z = y - b / 200
    def f(t):
        return np.where(t ** 3 > 0.008856, t ** 3, (t - 16.0 / 116.0) / 7.787)
    x, y, z = f(x) * 0.95047, f(y) * 1.00000, f(z) * 1.08883
    r = x * 3.2406 + y * -1.5372 + z * -0.4986
    g = x * -0.9689 + y * 1.8758 + z * 0.0415
    b_ = x * 0.0557 + y * -0.2040 + z * 1.0570
    def g2(t):
        return np.where(t > 0.0031308, 1.055 * np.power(np.clip(t, 0, None), 1 / 2.4) - 0.055, 12.92 * t)
    return np.clip(np.stack([g2(r), g2(g), g2(b_)], axis=-1) * 255.0, 0, 255)


def stats(lab, mask):
    out = []
    for i in range(3):
        ch = lab[..., i][mask]
        out.append((float(ch.mean()), float(ch.std()) if ch.size else 1.0))
    return out


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return
    ref_path, out_dir = sys.argv[1], sys.argv[2]
    files = [a for a in sys.argv[3:] if a.lower().endswith(".png")]
    os.makedirs(out_dir, exist_ok=True)

    ref = Image.open(ref_path).convert("RGBA")
    ref_rgb = np.asarray(ref)[..., :3].astype(np.float32)
    ref_a = np.asarray(ref)[..., 3] > 40
    ref_stats = stats(rgb_to_lab(ref_rgb), ref_a)

    for p in files:
        im = Image.open(p).convert("RGBA")
        arr = np.asarray(im).astype(np.float32)
        rgb, alpha = arr[..., :3], arr[..., 3]
        m = alpha > 40
        lab = rgb_to_lab(rgb)
        st = stats(lab, m)
        for i in range(3):
            mu, sd = st[i]
            rmu, rsd = ref_stats[i]
            lab[..., i] = (lab[..., i] - mu) / max(sd, 1e-3) * min(rsd, 40) + rmu
        out_rgb = lab_to_rgb(lab)
        # 收紧边缘（去掉白底残留造成的浅色描边）
        a = (alpha > 40).astype(np.uint8)
        pad = np.pad(a, 1, constant_values=0)
        eroded = (pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]) * 255
        alpha2 = np.where(alpha > 40, np.maximum(eroded, 0), alpha)
        out = np.dstack([out_rgb, alpha2]).astype(np.uint8)
        Image.fromarray(out, "RGBA").save(os.path.join(out_dir, os.path.basename(p)))
    print(f"ok {len(files)} frames -> {out_dir}")


if __name__ == "__main__":
    main()
