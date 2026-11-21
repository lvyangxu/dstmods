"""
部件拼装自检：对每个动画每一帧，量化检查部件之间是否"接上"。

指标：
- gap  = 两个部件 alpha 区域之间的最短距离（单位：游戏单位）。
  gap <= 0 表示重叠（接上了）；gap > 0 表示有缝。
- outside = 部件是否超出画布边界（会被裁掉）。

用法：
    python tools/kanim/check_rig.py <rig.json> [--tol 2]

退出码 0 = 全部通过；1 = 有失败项。
"""

import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview_compose import compose  # noqa: E402

# 需要"接上"的部件对（第一个必须与第二个重叠）
PAIRS = [
    ("petcat_head_front", "petcat_body_front"),
    ("petcat_head_side", "petcat_body_side2"),
    ("petcat_head_open", "petcat_body_pounce"),
    ("petcat_tail", "petcat_body_front"),
    ("petcat_tail", "petcat_body_side2"),
    ("petcat_tail", "petcat_body_pounce"),
]


def mask_of(cfg, anim, idx, sym_name, scale=2.0):
    """只渲染某一个部件（画布按整帧计算），返回 alpha mask。"""
    im = compose(cfg, anim, idx, scale, bg=None, only=sym_name)
    return np.asarray(im)[..., 3] > 40


def render_full(cfg, anim, idx, scale=2.0):
    return compose(cfg, anim, idx, scale, bg=None)


def gap_between(mask_a, mask_b, unit_px):
    """a 到 b 的最短距离（像素 -> 单位）。"""
    if not mask_a.any() or not mask_b.any():
        return float("inf")
    # b 的距离场
    inv = (~mask_b).astype(np.uint8)
    dist = cv2.distanceTransform(inv, cv2.DIST_L2, 5)
    d = float(dist[mask_a].min())
    if d <= 0.0:
        return 0.0
    return d / unit_px


def main():
    cfg_path = sys.argv[1]
    tol = float(sys.argv[sys.argv.index("--tol") + 1]) if "--tol" in sys.argv else 2.0
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    unit_px = float(cfg["scale"]) * 2.0  # 预览 scale=2

    present = {s["name"] for s in cfg["symbols"]}
    fails = 0
    print(f"{'动画':<12}{'帧':<4}{'部件对':<44}{'gap':>8}  结果")
    print("-" * 86)
    for a in cfg["animations"]:
        for i in range(len(a["frames"])):
            for a_sym, b_sym in PAIRS:
                if a_sym not in present or b_sym not in present:
                    continue
                # 该帧是否同时用到这两个部件
                used = {e["sym"] for e in a["frames"][i]["elements"]}
                if a_sym not in used or b_sym not in used:
                    continue
                ma = mask_of(cfg, a["name"], i, a_sym)
                mb = mask_of(cfg, a["name"], i, b_sym)
                # 两者画布尺寸一致（同 frame 同 compose 逻辑），直接比
                if ma.shape != mb.shape:
                    h = min(ma.shape[0], mb.shape[0]); w = min(ma.shape[1], mb.shape[1])
                    ma = ma[:h, :w]; mb = mb[:h, :w]
                g = gap_between(ma, mb, unit_px)
                # 头部类部件：要求其底边 20% 的像素有 >=30% 压在身体上
                ok = g <= tol
                if ok and a_sym.startswith("petcat_head"):
                    ys, xs = np.where(ma)
                    if len(ys):
                        y1 = ys.max()
                        r0 = max(0, int(y1 - (y1 - ys.min()) * 0.2))
                        band = ma[r0:y1 + 1, :]
                        body_band = mb[r0:r0 + band.shape[0], :band.shape[1]]
                        over = (band & body_band).sum()
                        ratio = over / max(1, band.sum())
                        if ratio < 0.30:
                            ok = False
                            g = -ratio  # 用负值标记"脖子没压住"
                if not ok:
                    fails += 1
                print(f"{a['name']:<12}{i:<4}{(a_sym+' <-> '+b_sym):<44}{g:>8.1f}  {'OK' if ok else 'FAIL'}")
    print("-" * 86)
    print(f"失败 {fails} 项")
    sys.exit(0 if fails == 0 else 1)


if __name__ == "__main__":
    main()
