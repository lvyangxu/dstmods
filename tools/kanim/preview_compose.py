"""
快速预览：与 make_rig.py 相同语义的部件合成器（秒级，便于调位置与自检）。

用法：
    python tools/kanim/preview_compose.py <rig.json> <frame> <out.png> [--anim idle_loop] [--scale 2]
    python tools/kanim/preview_compose.py <rig.json> --gif <out.gif> --anim walk_loop [--scale 2]

语义：
- 元素 x/y 为游戏单位，y 向上
- pivot 归一化（左上 0,0）；angle 逆时针；z 越小越靠前
- only=<symbol 名> 时只画该部件（画布范围仍按整帧计算，便于做部件间距检查）
"""

import json
import math
import sys

from PIL import Image


def compose(cfg, anim_name, frame_idx, out_scale=1.0, bg=(60, 50, 35, 255), only=None):
    unit = float(cfg.get("scale", 2.6))
    syms = {s["name"]: s for s in cfg["symbols"]}
    anim = next(a for a in cfg["animations"] if a["name"] == anim_name)
    frame = anim["frames"][frame_idx]

    items = []
    minx = miny = 1e9
    maxx = maxy = -1e9
    for e in frame["elements"]:
        s = syms[e["sym"]]
        img = Image.open(s["frames"][int(e.get("frame", 0))]).convert("RGBA")
        sc = float(e.get("scale", 1.0))
        px, py = s.get("pivot", [0.5, 1.0])
        x, y = float(e.get("x", 0)), float(e.get("y", 0))
        ang = math.radians(float(e.get("angle", 0)))
        pvx, pvy = px * img.width, py * img.height
        corners = [(-pvx, pvy), (img.width - pvx, pvy),
                   (img.width - pvx, pvy - img.height), (-pvx, pvy - img.height)]
        pts = []
        for (cx, cy) in corners:
            cxs, cys = cx * sc / unit, cy * sc / unit
            rx = cxs * math.cos(ang) - cys * math.sin(ang)
            ry = cxs * math.sin(ang) + cys * math.cos(ang)
            pts.append((x + rx, y + ry))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        minx = min(minx, min(xs))
        maxx = max(maxx, max(xs))
        miny = min(miny, min(ys))
        maxy = max(maxy, max(ys))
        items.append((float(e.get("z", 0)), e["sym"], img, sc, pvx, pvy, ang, x, y))

    pad = 4
    W = max(8, int((maxx - minx + pad * 2) * unit * out_scale))
    H = max(8, int((maxy - miny + pad * 2) * unit * out_scale))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    for z, sym, img, sc, pvx, pvy, ang, x, y in sorted(items, key=lambda t: -t[0]):
        if only is not None and sym != only:
            continue
        TX = (x - minx + pad) * unit * out_scale
        TY = (maxy - y + pad) * unit * out_scale
        s = sc * out_scale
        th = -ang
        cos_t, sin_t = math.cos(th), math.sin(th)
        inv_s = 1.0 / s
        a = cos_t * inv_s
        b = -sin_t * inv_s
        c = pvx - a * TX - b * TY
        d = sin_t * inv_s
        e = cos_t * inv_s
        f = pvy - d * TX - e * TY
        part = img.transform((W, H), Image.AFFINE, (a, b, c, d, e, f),
                             resample=Image.BICUBIC)
        canvas.alpha_composite(part)

    if bg is not None:
        out = Image.new("RGBA", (W, H), bg)
        out.alpha_composite(canvas)
        return out
    return canvas


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    out_scale = 2.0
    if "--scale" in sys.argv:
        out_scale = float(sys.argv[sys.argv.index("--scale") + 1])
    anim = sys.argv[sys.argv.index("--anim") + 1] if "--anim" in sys.argv else cfg["animations"][0]["name"]

    if "--gif" in sys.argv:
        gif_path = sys.argv[sys.argv.index("--gif") + 1]
        a = next(x for x in cfg["animations"] if x["name"] == anim)
        imgs = [compose(cfg, anim, i, out_scale) for i in range(len(a["frames"]))]
        w = max(i.width for i in imgs)
        h = max(i.height for i in imgs)
        pal_imgs = []
        for im in imgs:
            c = Image.new("RGBA", (w, h), (60, 50, 35, 255))
            c.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
            pal_imgs.append(c.convert("RGB"))
        master = Image.new("RGB", (w, h * len(pal_imgs)))
        for idx, im in enumerate(pal_imgs):
            master.paste(im, (0, idx * h))
        pal = master.quantize(colors=128, method=Image.MEDIANCUT)
        qs = [im.quantize(palette=pal, dither=Image.NONE) for im in pal_imgs]
        qs[0].save(gif_path, save_all=True, append_images=qs[1:],
                   duration=int(1000 / float(a.get("fps", 10))), loop=0, disposal=1)
        print("gif ->", gif_path, len(qs), "frames")
        return

    idx = int(sys.argv[2])
    out = sys.argv[3]
    im = compose(cfg, anim, idx, out_scale)
    im.save(out)
    print("saved", out, im.size)


if __name__ == "__main__":
    main()
