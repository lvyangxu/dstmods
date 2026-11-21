"""
把 AI 重绘的猫咪素材合成进 catcoon 的 build 图集，打包成 petcat_build.zip。

用法：
    python tools/build_atlas.py                 # 默认参数
    python tools/build_atlas.py --head-scale 1.3 --head-dy 10
    python tools/build_atlas.py --legs keep

工作原理：
- 以原版 catcoon 图集（base）为底，保持 build.bin/symbol/帧矩形完全不变；
- 对每一帧，先取「原版美术在该帧矩形内的 alpha 包围盒」作为锚点；
- 新素材按该包围盒缩放/底部对齐贴入，因此尺寸与位置和原版一致；
- 头部素材会先裁掉下半部分的胸毛（胸毛由身体负责），避免头过大盖住身体。
"""

import argparse
import math
import os
import struct
import subprocess
import sys
import zipfile

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(os.environ.get("TEMP", "."), "petcat_art")
BUILD_BIN = os.path.join(ART, "build_petcat.bin")
BASE_ATLAS = os.path.join(ART, "catcoon_atlas_grey.png")
ASSETS = os.path.join(ROOT, "dist", "omni")
OUT_ZIP = os.path.join(ROOT, "pet-cat", "anim", "petcat_build.zip")
TEXCONV = r"E:\SteamLibrary\steamapps\common\Don't Starve Mod Tools\mod_tools\tools\bin\TextureConverter.exe"
W = H = 2048


def load_build():
    b = open(BUILD_BIN, "rb").read()
    o = 4
    ver, nsym, nfr = struct.unpack_from("<III", b, o)
    o += 12
    ln = struct.unpack_from("<I", b, o)[0]
    o += 4 + ln
    nmat = struct.unpack_from("<I", b, o)[0]
    o += 4
    for _ in range(nmat):
        l = struct.unpack_from("<I", b, o)[0]
        o += 4 + l
    syms = []
    for _ in range(nsym):
        h, n = struct.unpack_from("<II", b, o)
        o += 8
        frames = []
        for _ in range(n):
            fnum, dur = struct.unpack_from("<II", b, o)
            o += 8
            x, y, w, hh = struct.unpack_from("<ffff", b, o)
            o += 16
            vb, nv = struct.unpack_from("<II", b, o)
            o += 8
            frames.append((fnum, dur, x, y, w, hh, vb, nv))
        syms.append((h, frames))
    nv = struct.unpack_from("<I", b, o)[0]
    o += 4
    verts = struct.unpack_from("<" + "f" * (nv * 6), b, o)
    o += nv * 24
    nstr = struct.unpack_from("<I", b, o)[0]
    o += 4
    names = {}
    for _ in range(nstr):
        sh, l = struct.unpack_from("<II", b, o)
        o += 8
        names[sh] = b[o:o + l].decode("ascii", "replace")
        o += l
    return syms, verts, names


def frame_rect(f, verts):
    vb, nv = f[6], f[7]
    us = [verts[(vb + i) * 6 + 3] for i in range(nv)]
    vs = [verts[(vb + i) * 6 + 4] for i in range(nv)]
    return (int(min(us) * W), int(min(vs) * H), int(math.ceil(max(us) * W)), int(math.ceil(max(vs) * H)))


def crop_face(img, keep, feather=0.34):
    if keep >= 1:
        return img
    a = np.asarray(img).copy()
    h = a.shape[0]
    cut = int(h * keep)
    a[cut:, :, 3] = 0
    # 底部羽化，避免出现硬切线
    fade = max(1, int(h * feather))
    start = max(0, cut - fade)
    ramp = np.linspace(1.0, 0.0, cut - start, dtype=np.float32)[:, None]
    a[start:cut, :, 3] = (a[start:cut, :, 3].astype(np.float32) * ramp).astype(np.uint8)
    im = Image.fromarray(a, "RGBA")
    return im.crop(im.getbbox())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--head-scale", type=float, default=1.25)
    ap.add_argument("--head-dy", type=int, default=8)
    ap.add_argument("--face-keep", type=float, default=0.74, help="头部素材保留高度比例（裁掉下方胸毛）")
    ap.add_argument("--body-scale", type=float, default=0.95)
    ap.add_argument("--tail-scale", type=float, default=0.95)
    ap.add_argument("--legs", choices=["hide", "keep"], default="hide")
    ap.add_argument("--tail-mode", choices=["ai", "recolor"], default="recolor")
    ap.add_argument("--torso-mode", choices=["ai", "recolor"], default="ai")
    ap.add_argument("--torso-ai-frames", default="", help="逗号分隔的躯干帧号：这些帧用 AI 身体，其余重上色")
    ap.add_argument("--body-tone", choices=["ai", "grey"], default="grey")
    ap.add_argument("--stencil", choices=["none", "head", "all"], default="none", help="用原版 alpha 当剪影，保证轮廓与位置完全一致")
    ap.add_argument("--out", default=OUT_ZIP)
    args = ap.parse_args()

    for p in (BUILD_BIN, BASE_ATLAS):
        if not os.path.exists(p):
            sys.exit("缺少基础文件: " + p)
    syms, verts, names = load_build()
    base = Image.open(BASE_ATLAS).convert("RGBA")
    atlas = base.copy()

    def asset(name):
        return Image.open(os.path.join(ASSETS, name)).convert("RGBA")

    def face_only(img, w_keep=1.0, h_keep=1.0):
        w, h = img.size
        cx, cy = w / 2, h / 2
        return img.crop((int(cx - w * w_keep / 2), int(cy - h * h_keep / 2),
                         int(cx + w * w_keep / 2), int(cy + h * h_keep / 2)))

    front = face_only(crop_face(asset("gptimg_frame.png"), args.face_keep))
    side = face_only(crop_face(asset("head_side_cut.png"), args.face_keep))
    back = face_only(crop_face(asset("head_back_cut.png"), args.face_keep))
    atk_front = face_only(crop_face(asset("attack_front.png"), args.face_keep))
    atk_side = face_only(crop_face(asset("attack_side.png"), args.face_keep))
    b_front, b_side, b_sit = asset("body_front.png"), asset("body_side.png"), asset("body_sit.png")
    b_tail = asset("body_tail.png")

    def orig_bbox(f):
        x0, y0, x1, y1 = frame_rect(f, verts)
        a = np.asarray(base.crop((x0, y0, x1, y1)))[:, :, 3]
        m = a > 40
        if not m.any():
            return None
        ys, xs = np.where(m)
        return (x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()) + 1, y0 + int(ys.max()) + 1)

    def place(img, f, scale_w=1.0, dy=0, align="bottom", stencil=False):
        bb = orig_bbox(f)
        if bb is None:
            return
        x0, y0, x1, y1 = frame_rect(f, verts)
        bx0, by0, bx1, by1 = bb
        bw, bh = bx1 - bx0, by1 - by0
        s = min(bw * scale_w / img.width, bh / img.height)
        r = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
        px = bx0 + (bw - r.width) // 2
        py = by1 - r.height + dy if align == "bottom" else by0 + (bh - r.height) // 2 + dy
        arr = np.asarray(r).copy()
        # 去掉半透明残留：游戏里 premultiply + mipmap 会把 alpha 很低的像素放大成灰块
        arr[..., 3] = np.where(arr[..., 3] < 64, 0, arr[..., 3])
        if stencil:
            oa = np.asarray(base.crop((x0, y0, x1, y1)))[:, :, 3]
            m = Image.fromarray(oa).crop((px - x0, py - y0, px - x0 + r.width, py - y0 + r.height))
            arr[..., 3] = (arr[..., 3].astype(np.float32) * (np.asarray(m).astype(np.float32) / 255.0)).astype(np.uint8)
        r = Image.fromarray(arr, "RGBA")
        atlas.paste((0, 0, 0, 0), (x0, y0, x1, y1))
        atlas.alpha_composite(r.transpose(Image.FLIP_TOP_BOTTOM), (px, py))

    def grey_body(img, top=118, bottom=238, white_from=0.55):
        """把 AI 身体改成上灰下白，避免白胸毛被剪影套到脸周围"""
        a = np.asarray(img).astype(np.float32)
        al = a[..., 3]
        L = a[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        h, w = a.shape[:2]
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        band = np.clip((yy - white_from) / max(1e-3, 1 - white_from), 0, 1)
        tone = top + (bottom - top) * band
        shade = np.clip(L / max(1e-3, float(np.percentile(L[al > 40], 85))), 0, 1.15)
        val = np.clip(tone * (0.72 + 0.38 * shade), 0, 255)
        out = np.stack([val, val, val], axis=-1)
        ink = (L < 62) & (al > 40)
        out[ink] = np.array([38, 38, 42], np.float32)
        return Image.fromarray(np.dstack([np.clip(out, 0, 255), al]).astype(np.uint8), "RGBA")

    def mask64(im):
        a = np.asarray(im)[:, :, 3] > 60
        return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((64, 64), Image.BILINEAR)) > 128

    head = [fr for h, fr in syms if names.get(h) == "catcoon_head"][0]
    refs = {0: front, 1: side, 2: back}
    rm = {k: mask64(v) for k, v in refs.items()}
    attack = {9: atk_front, 13: atk_front, 17: atk_side}
    for i, f in enumerate(head):
        if i in attack:
            place(attack[i], f, args.head_scale, args.head_dy, "center", args.stencil in ("head", "all"))
        elif i in refs:
            place(refs[i], f, args.head_scale, args.head_dy, "center", args.stencil in ("head", "all"))
        else:
            x0, y0, x1, y1 = frame_rect(f, verts)
            m = mask64(base.crop((x0, y0, x1, y1)).transpose(Image.FLIP_TOP_BOTTOM))
            best = max(refs, key=lambda k: (m & rm[k]).sum() / max(1, (m | rm[k]).sum()))
            place(refs[best], f, args.head_scale, args.head_dy, "center", args.stencil in ("head", "all"))

    def recolor_keep_shape(img):
        """保留原图形状，只把黑白环纹压成灰白毛色"""
        a = np.asarray(img).astype(np.float32)
        al = a[..., 3]
        m = al > 20
        if not m.any():
            return img
        L = a[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        lo, hi = np.percentile(L[m], 10), np.percentile(L[m], 90)
        t = np.clip((L - lo) / max(1e-3, hi - lo), 0, 1)
        t = 0.10 + 0.90 * t
        dark = np.array([62, 62, 68], np.float32)
        light = np.array([168, 167, 163], np.float32)
        out = dark[None, None, :] * (1 - t[..., None]) + light[None, None, :] * t[..., None]
        return Image.fromarray(np.dstack([np.clip(out, 0, 255), al]).astype(np.uint8), "RGBA")

    torso = [fr for h, fr in syms if names.get(h) == "catcoon_torso"][0]
    brefs = {0: b_front, 1: b_side, 2: b_sit}
    brm = {k: mask64(v) for k, v in brefs.items()}
    ai_frames = {int(x) for x in str(args.torso_ai_frames).split(",") if x.strip().isdigit()}
    for f in torso:
        x0, y0, x1, y1 = frame_rect(f, verts)
        use_ai = (args.torso_mode == "ai") or (f[0] in ai_frames)
        if not use_ai:
            cur = base.crop((x0, y0, x1, y1)).transpose(Image.FLIP_TOP_BOTTOM)
            atlas.paste((0, 0, 0, 0), (x0, y0, x1, y1))
            atlas.alpha_composite(recolor_keep_shape(cur).transpose(Image.FLIP_TOP_BOTTOM), (x0, y0))
            continue
        m = mask64(base.crop((x0, y0, x1, y1)).transpose(Image.FLIP_TOP_BOTTOM))
        bb = orig_bbox(f)
        ratio = (bb[2] - bb[0]) / max(1, bb[3] - bb[1]) if bb else 1.0
        if ratio > 1.25:
            best = 1
        else:
            best = max(brefs, key=lambda k: (m & brm[k]).sum() / max(1, (m | brm[k]).sum()))
        body_img = grey_body(brefs[best]) if args.body_tone == "grey" else brefs[best]
        place(body_img, f, args.body_scale, 0, "bottom", args.stencil == "all")

    for name in ("catcoon_tail", "catcoon_tail_flick"):
        for f in [fr for h, fr in syms if names.get(h) == name][0]:
            if args.tail_mode == "ai":
                place(b_tail, f, args.tail_scale)
            else:
                x0, y0, x1, y1 = frame_rect(f, verts)
                cur = base.crop((x0, y0, x1, y1)).transpose(Image.FLIP_TOP_BOTTOM)
                atlas.paste((0, 0, 0, 0), (x0, y0, x1, y1))
                atlas.alpha_composite(recolor_keep_shape(cur).transpose(Image.FLIP_TOP_BOTTOM), (x0, y0))

    if args.legs == "hide":
        for f in [fr for h, fr in syms if names.get(h) == "catcoon_leg"][0]:
            x0, y0, x1, y1 = frame_rect(f, verts)
            atlas.paste((0, 0, 0, 0), (x0, y0, x1, y1))

    flipped = atlas.transpose(Image.FLIP_TOP_BOTTOM)
    tmp_png = os.path.join(ART, "atlas_build.png")
    tmp_tex = os.path.join(ART, "atlas_build.tex")
    flipped.save(tmp_png)
    subprocess.run([TEXCONV, "-f", "bc3", "-p", "opengl", "--mipmap", "--premultiply",
                    "-o", tmp_tex, "-i", tmp_png],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(BUILD_BIN, "build.bin")
        z.write(tmp_tex, "atlas-0.tex")
    print("ok ->", args.out, os.path.getsize(args.out), "bytes")


if __name__ == "__main__":
    main()
