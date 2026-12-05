"""
从配置生成自定义角色的 anim.bin + build.bin + atlas（不依赖官方编译器）。

配置示例（JSON）：
{
  "bank": "petcat",
  "build": "petcat",
  "symbol": "petcat",
  "scale": 2.0,                      # 图片像素 -> 游戏单位（越小角色越大）
  "animations": [
    {"name": "idle_loop", "fps": 30, "frames": ["art/idle_0.png", "art/idle_1.png"]},
    {"name": "walk_loop", "fps": 30, "frames": ["art/walk_0.png", "..."]}
  ]
}

用法：
    python tools/kanim/make_char.py <config.json> <out.zip> [--atlas-size 2048]

说明：
- 单 symbol，每帧一张完整图（头身尾脚烘焙在一起），不存在拼接缝；
- 每帧的局部坐标：脚底在 y=0，水平居中；bounds 与顶点按图片尺寸 / scale 计算；
- 动画帧直接引用对应的 build 帧（索引一一对应）。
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

def _find_texconv():
    """TextureConverter 的位置随 Steam 库变化，这里自动找（也支持环境变量覆盖）。"""
    import os
    env = os.environ.get("DST_TEXCONV")
    if env and os.path.exists(env):
        return env
    roots = [
        r"C:\SteamLibrary\steamapps\common",
        r"D:\SteamLibrary\steamapps\common",
        r"E:\SteamLibrary\steamapps\common",
        r"D:\Program Files (x86)\Steam\steamapps\common",
        r"C:\Program Files (x86)\Steam\steamapps\common",
    ]
    for r in roots:
        p = os.path.join(r, "Don't Starve Mod Tools", "mod_tools", "tools", "bin", "TextureConverter.exe")
        if os.path.exists(p):
            return p
    raise SystemExit("找不到 TextureConverter.exe，请装 Don't Starve Mod Tools 或设置 DST_TEXCONV")


TEXCONV = _find_texconv()


def sdbm(s):
    h = 0
    for c in s.encode("utf-8"):
        h = (c + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


bleed_gap = 10

def shelf_pack(sizes, size):
    """按高度降序的货架装箱，返回每个原索引的 (x, y)（左上角像素坐标）"""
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
            y += shelf_h + 2
            shelf_h = 0
        if y + h > size:
            raise SystemExit(f"图集放不下：{w}x{h} 在 {size} 画布（共 {len(sizes)} 张）")
        out[i] = (x, y)
        x += w + 2
        shelf_h = max(shelf_h, h)
    return out


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    out_zip = sys.argv[2]
    atlas_size = 4096
    uv_mode = int(sys.argv[sys.argv.index("--uv") + 1]) if "--uv" in sys.argv else 0
    flip = ("--no-flip" not in sys.argv)
    if "--atlas-size" in sys.argv:
        atlas_size = int(sys.argv[sys.argv.index("--atlas-size") + 1])

    bank = cfg["bank"]
    build = cfg["build"]
    symbol = cfg.get("symbol", build)
    scale = float(cfg.get("scale", 1.0))

    anims = cfg["animations"]
    images = []
    for a in anims:
        for p in a["frames"]:
            if not os.path.exists(p):
                raise SystemExit("缺少图片: " + p)
            images.append(p)

    # 载入并打包
    imgs = [Image.open(p).convert("RGBA") for p in images]
    positions = shelf_pack([im.size for im in imgs], atlas_size)
    atlas = Image.new("RGBA", (atlas_size, atlas_size), (0, 0, 0, 0))
    rects = []
    bleed = 8
    for im, (x, y) in zip(imgs, positions):
        # 边缘外扩：把边框像素向外复制，防止 mipmap 采到相邻帧/透明区
        arr = np.asarray(im)
        padded = np.pad(arr, ((bleed, bleed), (bleed, bleed), (0, 0)), mode="edge")
        atlas.alpha_composite(Image.fromarray(padded, "RGBA"), (x - bleed, y - bleed))
        rects.append((x, y, im.width, im.height))

    # ---- build.bin ----
    symbol_hash = sdbm(symbol)
    verts = []
    frames = []
    frame_index = 0
    for im, (ax, ay, aw, ah) in zip(imgs, rects):
        w = aw / scale
        h = ah / scale
        u0, u1 = ax / atlas_size, (ax + aw) / atlas_size
        # PNG 左上为原点；KTEX 采样 v 向上，这里按 1 - v 处理
        if uv_mode == 0:
            v0, v1 = 1.0 - (ay + ah) / atlas_size, 1.0 - ay / atlas_size
        else:
            v0, v1 = ay / atlas_size, (ay + ah) / atlas_size
        vb = len(verts) // 6
        # 两个三角形：左下-右下-右上 / 左下-右上-左上
        tri = [
            (-w / 2, 0.0, u0, v0), (w / 2, 0.0, u1, v0), (w / 2, h, u1, v1),
            (-w / 2, 0.0, u0, v0), (w / 2, h, u1, v1), (-w / 2, h, u0, v1),
        ]
        for (x, y, u, v) in tri:
            verts += [x, y, 0.0, u, v, 0.0]
        frames.append((frame_index, 1, 0.0, h / 2, w, h, vb, 6))
        frame_index += 1

    b = bytearray(b"BILD")
    b += struct.pack("<I", 6)
    b += struct.pack("<II", 1, len(frames))
    name_b = build.encode()
    b += struct.pack("<I", len(name_b)) + name_b
    atlas_name = b"atlas-0.tex"
    b += struct.pack("<I", 1) + struct.pack("<I", len(atlas_name)) + atlas_name
    b += struct.pack("<II", symbol_hash, len(frames))
    for (fnum, dur, bx, by, bw, bh, vb, nv) in frames:
        b += struct.pack("<II", fnum, dur)
        b += struct.pack("<ffff", bx, by, bw, bh)
        b += struct.pack("<II", vb, nv)
    b += struct.pack("<I", len(verts) // 6)
    b += struct.pack("<" + "f" * len(verts), *verts)
    strings = [(symbol_hash, symbol.encode())]
    b += struct.pack("<I", len(strings))
    for sh, s in strings:
        b += struct.pack("<II", sh, len(s)) + s
    build_bin = bytes(b)

    # ---- anim.bin ----
    hash_table = {}
    hash_table[symbol_hash] = symbol
    bank_hash = sdbm(bank)
    hash_table[bank_hash] = bank
    anim_records = []
    cursor = 0
    for a in anims:
        n = len(a["frames"])
        hash_table[sdbm(a["name"])] = a["name"]
        anim_frames = []
        for i in range(n):
            (fnum, dur, bx, by, bw, bh, vb, nv) = frames[cursor + i]
            anim_frames.append(((bx, by, bw, bh), [], [(symbol_hash, cursor + i, symbol_hash, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)]))
        anim_records.append((a["name"].encode(), 255, bank_hash, float(a.get("fps", 30)), anim_frames))
        cursor += n

    out = bytearray(b"ANIM")
    n_elems = sum(len(fr[2]) for a in anim_records for fr in a[4])
    n_frames = sum(len(a[4]) for a in anim_records)
    n_events = 0
    out += struct.pack("<I", 4)
    out += struct.pack("<IIII", n_elems, n_frames, n_events, len(anim_records))
    for name_b2, facing, bh_, fps, fs in anim_records:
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

    # ---- 贴图 ----
    tmp = tempfile.mkdtemp(prefix="petcat_atlas_")
    png_path = os.path.join(tmp, "atlas.png")
    tex_path = os.path.join(tmp, "atlas.tex")
    (atlas.transpose(Image.FLIP_TOP_BOTTOM) if flip else atlas).save(png_path)
    subprocess.run([TEXCONV, "-f", "bc3", "-p", "opengl", "--mipmap", "--premultiply",
                    "-o", tex_path, "-i", png_path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    os.makedirs(os.path.dirname(out_zip) or ".", exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("anim.bin", anim_bin)
        z.writestr("build.bin", build_bin)
        z.write(tex_path, "atlas-0.tex")
    print(f"ok -> {out_zip}  bank={bank} build={build} anims={len(anims)} frames={len(frames)} "
          f"size={os.path.getsize(out_zip)}")


if __name__ == "__main__":
    main()
