"""
把自定义 bank 里的动作渲染成 GIF（带游戏风格背景），不用启动游戏。

用法：
    python tools/kanim/preview_gif.py <petcat.zip> <out_dir> [--scale 2] [--bg 60,50,35]

依赖：node + tools/anim-render（dstjs）
输出：<out_dir>/<anim>.gif
"""

import json
import os
import shutil
import subprocess
import sys

from PIL import Image

NODE = r"C:\Users\anshi\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"
RENDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "anim-render", "render.mjs")
FPS = {"idle_loop": 8, "walk_loop": 12, "atk": 15, "hit": 10, "death": 6, "walk_pre": 12, "walk_pst": 12}


def anim_list(zip_path):
    out = subprocess.run([NODE, RENDER, "--anim", zip_path, "--build", zip_path, "--list"],
                         capture_output=True, text=True, encoding="utf-8", errors="ignore")
    names = {}
    for line in out.stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("load"):
            continue
        parts = line.split()
        if len(parts) >= 3 and parts[1].startswith("facing="):
            name = parts[0]
            frames = int(parts[2].split("=")[1])
            names[name] = frames
    return names


def render_frames(zip_path, anim, count, tmp):
    for i in range(count):
        subprocess.run([NODE, RENDER, "--anim", zip_path, "--build", zip_path,
                        "--name", anim, "--facing", "255",
                        "--frames", str(i), "--out", tmp],
                       check=True, capture_output=True)
    return [os.path.join(tmp, f"{anim}_{str(i).zfill(2)}.png") for i in range(count)]


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    zip_path, out_dir = sys.argv[1], sys.argv[2]
    scale = int(sys.argv[sys.argv.index("--scale") + 1]) if "--scale" in sys.argv else 2
    bg_arg = sys.argv[sys.argv.index("--bg") + 1] if "--bg" in sys.argv else "60,50,35"
    bg = tuple(int(x) for x in bg_arg.split(","))

    os.makedirs(out_dir, exist_ok=True)
    anims = anim_list(zip_path)
    for name, count in anims.items():
        if name in ("frozen", "frozen_loop_pst", "electrocute"):
            continue
        tmp = os.path.join(out_dir, "_tmp_" + name)
        os.makedirs(tmp, exist_ok=True)
        files = render_frames(zip_path, name, count, tmp)
        rgbs = []
        for f in files:
            im = Image.open(f).convert("RGBA")
            if scale != 1:
                im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            canvas = Image.new("RGBA", im.size, bg + (255,))
            canvas.alpha_composite(im)
            rgbs.append(canvas.convert("RGB"))
        if not rgbs:
            continue
        # 所有帧共用一套调色板（否则多帧 GIF 会花屏）
        w = max(r.width for r in rgbs)
        h = sum(r.height for r in rgbs)
        master = Image.new("RGB", (w, h), bg)
        y = 0
        for r in rgbs:
            master.paste(r, (0, y))
            y += r.height
        pal = master.quantize(colors=128, method=Image.MEDIANCUT)
        frames = [r.quantize(palette=pal, dither=Image.NONE) for r in rgbs]
        gif = os.path.join(out_dir, f"{name}.gif")
        fps = FPS.get(name, 10)
        frames[0].save(gif, save_all=True, append_images=frames[1:],
                       duration=int(1000 / fps), loop=0, disposal=1, optimize=False)
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"{name}: {count} frames, {fps}fps -> {gif}")


if __name__ == "__main__":
    main()
