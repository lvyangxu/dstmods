"""
把 rig.json 的每一帧在本地合成成整图，再用单 symbol 打包（make_char）。

理由：DST build/anim 的元素变换原点语义在预览器与游戏之间难以对齐，
运行时变换容易错位。部件仍然复用（同一批图），但输出是烘焙好的整帧，
所见即所得，不会出现部件漂移。

用法：
    python tools/kanim/build_from_rig.py <rig.json> <out_dir> [--scale 2]
输出：
    <out_dir>/<anim>_<i>.png  +  <out_dir>/char.json
"""

import json
import os
import sys

import numpy as np

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview_compose import compose  # noqa: E402

FPS = {"idle_loop": 8, "walk_loop": 10, "walk_pre": 10, "walk_pst": 10,
       "atk": 12, "hit": 10, "death": 6, "frozen": 8,
       "frozen_loop_pst": 8, "electrocute": 8}


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    rig = json.load(open(sys.argv[1], encoding="utf-8"))
    out_dir = sys.argv[2]
    scale = float(rig.get("scale", 2.6))
    os.makedirs(out_dir, exist_ok=True)

    # 1) 合成所有帧（透明背景），记录统一画布
    frames = {}
    for a in rig["animations"]:
        imgs = []
        for i in range(len(a["frames"])):
            im = compose(rig, a["name"], i, 1.0, bg=None)
            bb = im.getbbox()
            imgs.append((im, bb))
        frames[a["name"]] = imgs

    # 统一缩放到目标高度（控制图集占用）
    TARGET_H = 460
    tallest = max((bb[3] - bb[1]) for imgs in frames.values() for _, bb in imgs if bb)
    k = TARGET_H / max(tallest, 1)
    resized = {}
    for name, imgs in frames.items():
        out = []
        for im, bb in imgs:
            if bb:
                crop = im.crop(bb)
                nw, nh = max(1, int(crop.width * k)), max(1, int(crop.height * k))
                out.append((crop.resize((nw, nh), Image.LANCZOS), (0, 0, nw, nh)))
            else:
                out.append((im, bb))
        resized[name] = out
    frames = resized

    # 统一画布：按"头部锚点两侧的最大延伸"算，保证尾巴摆到哪都放得下
    def head_anchor(arr_img):
        arr = np.asarray(arr_img)[..., 3] > 40
        h, w = arr.shape
        band = arr[: max(1, int(h * 0.35)), :]
        ys_b, xs_b = np.where(band)
        return float(xs_b.mean()) if len(xs_b) else w / 2.0

    info = {}
    left_ext = right_ext = 0.0
    maxh = 0
    for name, imgs in frames.items():
        lst = []
        for im, bb in imgs:
            anchor = head_anchor(im)
            lst.append((im, bb, anchor))
            if bb:
                left_ext = max(left_ext, anchor - bb[0])
                right_ext = max(right_ext, bb[2] - anchor)
                maxh = max(maxh, bb[3] - bb[1])
        info[name] = lst
    MARGIN = 12
    maxw = int(left_ext + right_ext + MARGIN * 2)
    maxh = int(maxh + MARGIN * 2)
    ANCHOR_X = left_ext + MARGIN

    anims_cfg = []
    for a in rig["animations"]:
        name = a["name"]
        out_files = []
        for i, (im, bb, anchor) in enumerate(info[name]):
            canvas = Image.new("RGBA", (maxw, maxh), (0, 0, 0, 0))
            if bb:
                crop = im.crop(bb)
                x = int(round(ANCHOR_X - (anchor - bb[0])))
                y = maxh - MARGIN - crop.height
                canvas.alpha_composite(crop, (x, y))
            path = os.path.join(out_dir, f"{name}_{i}.png")
            canvas.save(path)
            out_files.append(path)
        anims_cfg.append({
            "name": name,
            "fps": a.get("fps", FPS.get(name, 10)),
            "scale": scale,
            "frames": out_files,
        })

    char = {"bank": rig["bank"], "build": rig.get("build", rig["bank"]),
            "symbol": "petcat", "scale": scale, "animations": anims_cfg}
    cfg_path = os.path.join(out_dir, "char.json")
    json.dump(char, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"ok {len(anims_cfg)} anims, canvas {maxw}x{maxh} -> {cfg_path}")


if __name__ == "__main__":
    main()
