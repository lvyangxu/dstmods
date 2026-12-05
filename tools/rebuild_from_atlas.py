"""直接从原 atlas 里按每一帧的矩形抠出源帧，再用 make_char 重打包。

关键点：不经过渲染器（渲染画布有 padding，会导致帧尺寸/锚点偏差），
而是用 build.bin 里的 UV 矩形直接裁图 —— 这样重打包后的世界尺寸与原 build 完全一致。

用法：
    python tools/rebuild_from_atlas.py <src.zip> <out_dir> <char_json> <out_zip> [bank_name]
"""
import json
import os
import subprocess
import sys
import zipfile

import numpy as np
from PIL import Image

sys.path.insert(0, r"D:\dev\dstmods\tools\kanim")
sys.path.insert(0, r"D:\dev\dstmods\tools")
import anim_bin as ab
import build_bin as bb
import tex2png

NEW_ANIMS = [
    ("tailhug_pre", 8, ["hug_pre.png"]),
    ("tailhug_loop", 6, ["hug_loop.png"]),
    ("tailhug_pst", 8, ["hug_pst.png"]),
]
HUG_DIR = r"D:\dev\dstmods\dist\omni\hug_frames"


def main():
    src_zip, out_dir, char_json, out_zip = sys.argv[1:5]
    bank = sys.argv[5] if len(sys.argv) > 5 else "petcat"
    os.makedirs(out_dir, exist_ok=True)
    z = zipfile.ZipFile(src_zip)
    b = bb.parse(z.read("build.bin"))
    a = ab.parse(z.read("anim.bin"))
    tmp_tex = os.path.join(out_dir, "_atlas.tex")
    open(tmp_tex, "wb").write(z.read("atlas-0.tex"))
    atlas = np.array(tex2png.decode(tmp_tex)[0])
    H, W = atlas.shape[:2]

    verts = b["vertices"]
    frames_list = b["symbols"][0][1]

    # 每帧的像素矩形：直接用该帧 6 个顶点里的 UV
    rects = []
    for i in range(len(frames_list)):
        base = i * 6 * 6
        u0, v0 = verts[base + 3], verts[base + 4]
        u1, v1 = verts[base + 2 * 6 + 3], verts[base + 2 * 6 + 4]
        ax, ay = int(round(u0 * W)), int(round(v0 * H))
        aw, ah = int(round((u1 - u0) * W)), int(round((v1 - v0) * H))
        rects.append((ax, ay, aw, ah))

    # 按动画导出帧
    cfg = {"bank": bank, "build": bank, "symbol": "petcat", "scale": 0.0, "animations": []}
    exported = {}
    for name, facing, bank_hash, fps, frames in a["anims"]:
        files = []
        for j, (bounds, _ev, elems) in enumerate(frames):
            bf = elems[0][1]
            if bf not in exported:
                ax, ay, aw, ah = rects[bf]
                crop = atlas[ay:ay + ah, ax:ax + aw]
                p = os.path.join(out_dir, f"f{bf:03d}.png")
                Image.fromarray(crop, "RGBA").save(p)
                exported[bf] = (p, aw / bounds[2])      # px per world unit
            files.append(exported[bf][0])
        cfg["animations"].append({"name": name.decode() if isinstance(name, bytes) else name,
                                  "fps": int(round(fps)), "frames": files})
    # 所有帧的 ppu 应一致，取众数
    ppus = [v[1] for v in exported.values()]
    ppu = float(np.median(ppus))
    cfg["scale"] = ppu
    print(f"导出 {len(exported)} 帧，ppu={ppu:.4f}")

    for name, fps, files in NEW_ANIMS:
        cfg["animations"].append({"name": name, "fps": fps,
                                  "frames": [os.path.join(HUG_DIR, f) for f in files]})
    json.dump(cfg, open(char_json, "w", encoding="utf-8"), indent=1)
    r = subprocess.run([sys.executable, r"D:\dev\dstmods\tools\kanim\make_char.py",
                        char_json, out_zip, "--uv", "1"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    print(r.stdout.strip()[-300:])
    if r.returncode != 0:
        print(r.stderr[-500:])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
