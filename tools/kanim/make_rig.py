"""
多部件 rig 版角色打包器：一个 bank 放多个 symbol，每动画帧只给各 symbol 的变换。

相比 make_char.py（单 symbol 逐帧整图），这个版本是"部件拼装"：
部件图只准备一份，动画只改变换 → 不会出现身体漂移/尾巴闪烁。

配置示例：
{
  "bank": "petcat", "build": "petcat", "scale": 2.6,
  "symbols": [
    {"name": "petcat_body", "pivot": [0.5, 1.0], "frames": ["parts/body_side.png"]},
    {"name": "petcat_head", "pivot": [0.5, 1.0], "frames": ["parts/head_side.png"]},
    {"name": "petcat_tail", "pivot": [0.1, 0.9], "frames": ["parts/tail.png"]},
    {"name": "petcat_leg",  "pivot": [0.5, 0.1], "frames": ["parts/leg_a.png", "parts/leg_b.png"]}
  ],
  "animations": [
    {"name": "idle_loop", "fps": 8, "frames": [
      {"elements": [
        {"sym": "petcat_body", "frame": 0, "x": 0, "y": 0, "angle": 0, "scale": 1, "z": 0},
        ...
      ]},
      ...
    ]}
  ]
}

坐标说明：x/y 以像素为单位（会按 scale 换算成游戏单位），y 向上为正；
angle 单位为度，逆时针；pivot 是旋转中心（归一化，左上为 0,0）。
"""

import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

TEXCONV = r"E:\SteamLibrary\steamapps\common\Don't Starve Mod Tools\mod_tools\tools\bin\TextureConverter.exe"
MAX_ATLAS = 4096


def sdbm(s):
    h = 0
    for c in s.encode("utf-8"):
        h = (c + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def shelf_pack(sizes, size, gap=10):
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    out = [None] * len(sizes)
    x = y = 0
    shelf_h = 0
    for i in order:
        w, h = sizes[i]
        if w > size or h > size:
            raise SystemExit(f"单张图 {w}x{h} 超过画布 {size}")
        if x + w > size:
            x = 0
            y += shelf_h + gap
            shelf_h = 0
        if y + h > size:
            raise SystemExit(f"图集放不下（共 {len(sizes)} 张）")
        out[i] = (x, y)
        x += w + gap
        shelf_h = max(shelf_h, h)
    return out


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cfg_path, out_zip = sys.argv[1], sys.argv[2]
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    scale = float(cfg.get("scale", 2.6))
    bank = cfg["bank"]
    build = cfg.get("build", bank)

    # ---- 收集所有 symbol 帧图 ----
    sym_specs = cfg["symbols"]
    images = []
    sym_index = {}
    for si, s in enumerate(sym_specs):
        sym_index[s["name"]] = si
        for p in s["frames"]:
            if not os.path.exists(p):
                raise SystemExit("缺少部件图: " + p)
            images.append(p)

    imgs = [Image.open(p).convert("RGBA") for p in images]
    positions = shelf_pack([im.size for im in imgs], MAX_ATLAS)
    atlas = Image.new("RGBA", (MAX_ATLAS, MAX_ATLAS), (0, 0, 0, 0))
    rects = []
    bleed = 8
    for im, (x, y) in zip(imgs, positions):
        arr = np.asarray(im)
        padded = np.pad(arr, ((bleed, bleed), (bleed, bleed), (0, 0)), mode="edge")
        atlas.alpha_composite(Image.fromarray(padded, "RGBA"), (x - bleed, y - bleed))
        rects.append((x, y, im.width, im.height))

    # ---- build.bin：每个 symbol 的帧带顶点（相对 pivot）----
    verts = []
    symbols_out = []
    frame_sizes = {}
    img_cursor = 0
    for s in sym_specs:
        pivot = s.get("pivot", [0.5, 1.0])
        px, py = float(pivot[0]), float(pivot[1])
        frames = []
        for fi, _ in enumerate(s["frames"]):
            im = imgs[img_cursor]
            ax, ay, aw, ah = rects[img_cursor]
            img_cursor += 1
            w = aw / scale
            h = ah / scale
            u0, u1 = ax / MAX_ATLAS, (ax + aw) / MAX_ATLAS
            v0, v1 = ay / MAX_ATLAS, (ay + ah) / MAX_ATLAS
            # 相对 pivot 的局部坐标（y 向上）
            x0 = -px * w
            x1 = (1.0 - px) * w
            y0 = -(1.0 - py) * h      # 图片底部
            y1 = py * h               # 图片顶部
            vb = len(verts) // 6
            tri = [
                (x0, y0, u0, v0), (x1, y0, u1, v0), (x1, y1, u1, v1),
                (x0, y0, u0, v0), (x1, y1, u1, v1), (x0, y1, u0, v1),
            ]
            for (x, y, u, v) in tri:
                verts += [x, y, 0.0, u, v, 0.0]
            frames.append((fi, 1, (x0 + x1) / 2, (y0 + y1) / 2, w, h, vb, 6))
            frame_sizes[(s["name"], fi)] = (x0, x1, y0, y1)
        symbols_out.append((sdbm(s["name"]), frames))

    b = bytearray(b"BILD")
    b += struct.pack("<I", 6)
    b += struct.pack("<II", len(symbols_out), sum(len(f) for _, f in symbols_out))
    name_b = build.encode()
    b += struct.pack("<I", len(name_b)) + name_b
    atlas_name = b"atlas-0.tex"
    b += struct.pack("<I", 1) + struct.pack("<I", len(atlas_name)) + atlas_name
    for h, frames in symbols_out:
        b += struct.pack("<II", h, len(frames))
        for (fnum, dur, bx, by, bw, bh, vb, nv) in frames:
            b += struct.pack("<II", fnum, dur)
            b += struct.pack("<ffff", bx, by, bw, bh)
            b += struct.pack("<II", vb, nv)
    b += struct.pack("<I", len(verts) // 6)
    b += struct.pack("<" + "f" * len(verts), *verts)
    strings = [(sdbm(s["name"]), s["name"].encode()) for s in sym_specs]
    b += struct.pack("<I", len(strings))
    for sh, s in strings:
        b += struct.pack("<II", sh, len(s)) + s
    build_bin = bytes(b)

    # ---- anim.bin ----
    bank_hash = sdbm(bank)
    hash_table = {bank_hash: bank}
    for s in sym_specs:
        hash_table[sdbm(s["name"])] = s["name"]

    anims = []
    for a in cfg["animations"]:
        hash_table[sdbm(a["name"])] = a["name"]
        frames = []
        for fr in a["frames"]:
            elems = []
            for e in fr["elements"]:
                si = sym_index[e["sym"]]
                sh = sdbm(e["sym"])
                ang = math.radians(float(e.get("angle", 0)))
                sc = float(e.get("scale", 1))
                ca, sa = math.cos(ang) * sc, math.sin(ang) * sc
                tx = float(e.get("x", 0))
                ty = -float(e.get("y", 0))
                z = float(e.get("z", 0))
                box_ = frame_sizes[(e["sym"], int(e.get("frame", 0)))]
                cx_ = (box_[0] + box_[1]) / 2
                cy_ = (box_[2] + box_[3]) / 2
                elems.append((sh, int(e.get("frame", 0)), sh, ca, sa, -sa, ca, tx + cx_, ty + cy_, z))
            # bounds：按本帧所有元素的包围盒算
            xs, ys = [], []
            for e in fr["elements"]:
                x0, x1, y0, y1 = frame_sizes[(e["sym"], int(e.get("frame", 0)))]
                sc = float(e.get("scale", 1))
                tx = float(e.get("x", 0))
                ty = -float(e.get("y", 0))
                xs += [tx + x0 * sc, tx + x1 * sc]
                ys += [ty + y0 * sc, ty + y1 * sc]
            M = 24.0
            bx = (min(xs) + max(xs)) / 2
            by = (min(ys) + max(ys)) / 2
            bw = max(1.0, max(xs) - min(xs)) + M * 2
            bh = max(1.0, max(ys) - min(ys)) + M * 2
            frames.append(((bx, by, bw, bh), [], elems))
        anims.append((a["name"].encode(), 255, bank_hash, float(a.get("fps", 10)), frames))

    out = bytearray(b"ANIM")
    out += struct.pack("<I", 4)
    n_elems = sum(len(fr[2]) for a in anims for fr in a[4])
    n_frames = sum(len(a[4]) for a in anims)
    out += struct.pack("<IIII", n_elems, n_frames, 0, len(anims))
    for name_b2, facing, bh_, fps, fs in anims:
        out += struct.pack("<I", len(name_b2)) + name_b2
        out += struct.pack("<B", facing)
        out += struct.pack("<I", bh_)
        out += struct.pack("<f", fps)
        out += struct.pack("<I", len(fs))
        for bounds, events, elems in fs:
            out += struct.pack("<ffff", *bounds)
            out += struct.pack("<I", len(events))
            out += struct.pack("<I", len(elems))
            for e in elems:
                out += struct.pack("<III", e[0], e[1], e[2])
                out += struct.pack("<fffffff", *e[3:10])
    out += struct.pack("<I", len(hash_table))
    for h, s in hash_table.items():
        sb = s.encode()
        out += struct.pack("<I", h) + struct.pack("<I", len(sb)) + sb
    anim_bin = bytes(out)

    tmp = tempfile.mkdtemp(prefix="petcat_rig_")
    png_path = os.path.join(tmp, "atlas.png")
    tex_path = os.path.join(tmp, "atlas.tex")
    atlas.transpose(Image.FLIP_TOP_BOTTOM).save(png_path)
    subprocess.run([TEXCONV, "-f", "bc3", "-p", "opengl", "--mipmap", "--premultiply",
                    "-o", tex_path, "-i", png_path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.makedirs(os.path.dirname(out_zip) or ".", exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("anim.bin", anim_bin)
        z.writestr("build.bin", build_bin)
        z.write(tex_path, "atlas-0.tex")
    print(f"ok -> {out_zip} bank={bank} symbols={len(sym_specs)} anims={len(anims)} "
          f"size={os.path.getsize(out_zip)}")


if __name__ == "__main__":
    main()
