"""
对"成品 zip"做逐帧自检（不依赖 rig.json，直接看最终渲染结果）。

检查项：
1. 连通性：每帧前景应该只有 1 个大连通块（头/身/尾必须相接）。
   出现 2 个以上超过阈值的连通块 => FAIL（部件脱开）。
2. 稳定性：同一动画各帧的"身体中心"（去掉尾巴后的质心）不应漂移超过阈值。

用法：
    python tools/kanim/check_ship.py <zip> [--scale 2] [--tol 6]
"""

import os
import re
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image

NODE = r"C:\Users\anshi\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"
RENDER = r"E:\dev\dstmods\tools\anim-render\render.mjs"
SKIP = {"frozen", "frozen_loop_pst", "electrocute"}
# 这些动画姿势本来就会大幅移动，不做"漂移"判定
DRIFT_EXEMPT = {"atk"}


def list_anims(zip_path, scale):
    out = subprocess.run([NODE, RENDER, "--list", "--anim", zip_path, "--build", zip_path],
                         capture_output=True, text=True, encoding="utf-8", errors="ignore")
    anims = {}
    for line in (out.stdout or "").splitlines():
        m = re.match(r"\s*([A-Za-z0-9_]+)\s+facing=\d+\s+frames=(\d+)", line)
        if m:
            anims[m.group(1)] = int(m.group(2))
    return anims


def render_anim(zip_path, name, nframes, scale, out_dir):
    args = [NODE, RENDER, "--anim", zip_path, "--build", zip_path,
            "--name", name, "--facing", "255", "--step", "1", "--scale", str(scale),
            "--out", out_dir]
    subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    files = sorted(f for f in os.listdir(out_dir) if f.endswith(".png"))
    return [os.path.join(out_dir, f) for f in files]


def body_center_x(img):
    """身体中心：按列统计像素数，取"最宽列 50% 以上"的那些列的中位数，
    细长的尾巴/胡须列会被排除。"""
    a = np.asarray(img)[:, :, 3] > 40
    counts = a.sum(axis=0)
    if counts.max() == 0:
        return a.shape[1] / 2.0
    xs = np.where(counts >= counts.max() * 0.5)[0]
    return float(np.median(xs)) if len(xs) else a.shape[1] / 2.0

def analyze(path):
    a = np.asarray(Image.open(path).convert("RGBA"))[..., 3]
    mask = (a > 40).astype(np.uint8)
    n, labels, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    comps = [(stats[i, cv2.CC_STAT_AREA], i) for i in range(1, n)]
    comps.sort(reverse=True)
    big = [c for c in comps if c[0] >= 200 * (mask.shape[0] * mask.shape[1]) / 100000]
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    # 与 normalize_frames 保持一致：脚底 18% 条带中心
    h = mask.shape[0]
    band = mask[max(0, int(h * 0.82)):, :]
    bys, bxs = np.where(band > 0)
    foot_cx = float(bxs.mean()) if len(bxs) else float(xs.mean())
    counts = mask.sum(axis=0)
    cols = np.where(counts >= counts.max() * 0.5)[0]
    body_cx = float(np.median(cols)) if len(cols) else float(xs.mean())
    return {"n_big": len(big), "areas": [c[0] for c in big][:4],
            "body_cx": body_cx, "foot_cx": foot_cx, "bbox": (xs.min(), ys.min(), xs.max(), ys.max())}


def main():
    zip_path = sys.argv[1]
    scale = float(sys.argv[sys.argv.index("--scale") + 1]) if "--scale" in sys.argv else 2.0
    tol = float(sys.argv[sys.argv.index("--tol") + 1]) if "--tol" in sys.argv else 10.0  # 10px@2x ≈ 1.9 游戏单位
    anims = list_anims(zip_path, scale)
    if not anims:
        print("没解析到动画列表，检查 render.mjs --list 输出")
        return
    fails = 0
    for name, count in anims.items():
        if name in SKIP:
            continue
        tmp = tempfile.mkdtemp(prefix=f"chk_{name}_")
        files = render_anim(zip_path, name, count, scale, tmp)
        infos = []
        for i, f in enumerate(files):
            info = analyze(f)
            if info is None:
                continue
            infos.append((i, info))
            flag = "OK"
            if info["n_big"] > 1:
                flag = "FAIL 断开"
                fails += 1
            print(f"{name:<12}#{i:<3} 连通块={info['n_big']} 最大块={info['areas']}  {flag}")
        if len(infos) > 1 and name not in DRIFT_EXEMPT:
            spreads = []
            for key in ("body_cx", "foot_cx"):
                if all(key in info for _, info in infos):
                    vals = [info[key] for _, info in infos]
                    spreads.append(max(vals) - min(vals))
            spread = min(spreads) if spreads else 0.0
            ok = spread <= tol
            if not ok:
                fails += 1
            print(f"{name:<12}身体中心漂移 {spread:.1f}px  {'OK' if ok else 'FAIL 漂移'}")
    print("-" * 60)
    print(f"失败 {fails} 项")
    sys.exit(0 if fails == 0 else 1)


if __name__ == "__main__":
    main()
