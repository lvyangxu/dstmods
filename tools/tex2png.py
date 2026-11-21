"""
DST / DS 的 .tex (KTEX) -> PNG 解码器。

用途：把原版 build 里的 `atlas-0.tex` 解成 PNG，改完配色再用
`TextureConverter.exe` 转回 tex（见 tools/README 或 docs/pet-cat-plan.md）。

用法：
    python tex2png.py <input.tex> <output.png> [--offset N] [--format dxt5|dxt1]

说明：
- 只解第 0 层 mipmap（够改图了）。
- KTEX 头长度在不同资源里不一样，默认从文件里自动猜：用「文件大小 - 各层 mip 尺寸之和」
  反推头长度；猜不出来时用 --offset 手动指定。
- 输出是**直通 alpha** 的 PNG（解码后会做 unpremultiply），
  转回 tex 时 TextureConverter 默认会重新 premultiply。
"""

import argparse
import struct
import sys

import numpy as np
from PIL import Image


def _bc3_size(w, h):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16


def _bc1_size(w, h):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 8


def _mip_chain(w, h, fmt):
    total = 0
    sizes = []
    while True:
        s = _bc3_size(w, h) if fmt == "dxt5" else _bc1_size(w, h)
        sizes.append((w, h, s))
        total += s
        if w == 1 and h == 1:
            break
        w = max(1, w // 2)
        h = max(1, h // 2)
    return total, sizes


def _read_u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def _read_u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def _read_u16be(buf, off):
    return struct.unpack_from(">H", buf, off)[0]


def guess_dimensions(buf):
    """KTEX 头里宽高是 little-endian uint16，位于 magic + 4 字节之后。"""
    w = _read_u16(buf, 8)
    h = _read_u16(buf, 10)
    if 0 < w <= 8192 and 0 < h <= 8192:
        return w, h
    raise ValueError("无法从头部读出宽高，试用 --offset 手动指定")


def guess_header_offset(buf, w, h, fmt):
    total, _ = _mip_chain(w, h, fmt)
    off = len(buf) - total
    if 0 <= off < 4096:
        return off
    # 有些资源会多/少一层 mip，退回常见的 18 字节
    return 18


def _unpremultiply(rgba):
    out = rgba.astype(np.float32)
    a = out[..., 3:4]
    nz = a[..., 0] > 0
    out[nz, :3] /= a[nz, :1] / 255.0
    return np.clip(out[..., :3], 0, 255).astype(np.uint8), rgba[..., 3]


def _decode_color_block(block):
    """block: (N, 8) uint8 -> (N, 16, 3) uint8"""
    c0 = block[:, 0].astype(np.uint16) | (block[:, 1].astype(np.uint16) << 8)
    c1 = block[:, 2].astype(np.uint16) | (block[:, 3].astype(np.uint16) << 8)
    idx = (block[:, 4].astype(np.uint32)
           | (block[:, 5].astype(np.uint32) << 8)
           | (block[:, 6].astype(np.uint32) << 16)
           | (block[:, 7].astype(np.uint32) << 24))

    def unpack565(c):
        r = ((c >> 11) & 0x1F).astype(np.float32) * (255.0 / 31.0)
        g = ((c >> 5) & 0x3F).astype(np.float32) * (255.0 / 63.0)
        b = (c & 0x1F).astype(np.float32) * (255.0 / 31.0)
        return np.stack([r, g, b], axis=-1)

    p0 = unpack565(c0)
    p1 = unpack565(c1)
    four = c0 > c1
    p2 = np.where(four[:, None], (2 * p0 + p1) / 3.0, (p0 + p1) / 2.0)
    p3 = np.where(four[:, None], (p0 + 2 * p1) / 3.0, 0.0)

    palette = np.stack([p0, p1, p2, p3], axis=1)  # (N, 4, 3)
    sel = np.stack([(idx >> (2 * i)) & 0x3 for i in range(16)], axis=1)  # (N,16)
    out = np.take_along_axis(palette, sel[:, :, None], axis=1)
    return np.clip(out, 0, 255).astype(np.uint8), four


def _decode_alpha_block(block):
    """block: (N, 8) uint8 -> (N, 16) uint8"""
    a0 = block[:, 0].astype(np.float32)
    a1 = block[:, 1].astype(np.float32)
    bits = (block[:, 2].astype(np.uint64)
            | (block[:, 3].astype(np.uint64) << 8)
            | (block[:, 4].astype(np.uint64) << 16)
            | (block[:, 5].astype(np.uint64) << 24)
            | (block[:, 6].astype(np.uint64) << 32)
            | (block[:, 7].astype(np.uint64) << 40))
    sel = np.stack([((bits >> (3 * i)) & 0x7).astype(np.int64) for i in range(16)], axis=1)

    eight = a0 > a1
    # 8 值模式：a2..a7 = 线性插值；6 值模式：a2..a5 插值，a6=0，a7=255
    t = np.stack([np.zeros_like(a0), np.ones_like(a0),
                  np.full_like(a0, 2), np.full_like(a0, 3),
                  np.full_like(a0, 4), np.full_like(a0, 5),
                  np.full_like(a0, 6), np.full_like(a0, 7)], axis=1)
    # 8 值：a0, a1, 然后 (7-i)*a0/7 + i*a1/7 for i in 1..6 -> 对应 index 2..7
    lin8 = np.stack([a0, a1], axis=1)
    for i in range(1, 7):
        lin8 = np.concatenate([lin8, (((7 - i) * a0 + i * a1) / 7.0)[:, None]], axis=1)
    lin6 = np.stack([a0, a1,
                     ((4 * a0 + 1 * a1) / 5.0),
                     ((3 * a0 + 2 * a1) / 5.0),
                     ((2 * a0 + 3 * a1) / 5.0),
                     ((1 * a0 + 4 * a1) / 5.0),
                     np.zeros_like(a0),
                     np.full_like(a0, 255.0)], axis=1)
    palette = np.where(eight[:, None], lin8, lin6)  # (N, 8)
    out = np.take_along_axis(palette, sel, axis=1)
    return np.clip(out, 0, 255).astype(np.uint8)


def decode(tex_path, fmt="dxt5", offset=None, max_size=None):
    buf = open(tex_path, "rb").read()
    if buf[:4] != b"KTEX":
        raise ValueError("不是 KTEX 文件")
    w, h = guess_dimensions(buf)
    if offset is None:
        offset = guess_header_offset(buf, w, h, fmt)
    if max_size:
        w = min(w, max_size)
        h = min(h, max_size)

    bw, bh = (w + 3) // 4, (h + 3) // 4
    n = bw * bh
    need = n * (16 if fmt == "dxt5" else 8)
    data = np.frombuffer(buf, dtype=np.uint8, count=need, offset=offset)
    blocks = data.reshape(n, 16 if fmt == "dxt5" else 8)

    if fmt == "dxt5":
        rgb, _ = _decode_color_block(blocks[:, 8:16])
        alpha = _decode_alpha_block(blocks[:, 0:8])
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=2)
    else:
        rgb, _ = _decode_color_block(blocks)
        rgba = np.concatenate([rgb, np.full(rgb.shape[:2] + (1,), 255, np.uint8)], axis=2)

    rgba = rgba.reshape(bh, bw, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(bh * 4, bw * 4, 4)
    rgba = rgba[:h, :w]

    rgb_out, alpha_out = _unpremultiply(rgba)
    img = np.concatenate([rgb_out, alpha_out[..., None]], axis=2)
    return Image.fromarray(img, "RGBA"), (w, h, offset)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--format", default="dxt5", choices=["dxt1", "dxt5"])
    ap.add_argument("--offset", type=int, default=None)
    ap.add_argument("--max-size", type=int, default=None, help="只解左上角这么多像素，用于快速试探")
    args = ap.parse_args()

    img, info = decode(args.input, args.format, args.offset, args.max_size)
    img.save(args.output)
    print(f"OK {args.output} size={img.size} w={info[0]} h={info[1]} header_offset={info[2]}")


if __name__ == "__main__":
    sys.exit(main())
