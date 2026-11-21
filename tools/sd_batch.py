"""
用本地 A1111 WebUI 的 API 批量重绘贴图帧（img2img + ControlNet）。

用法：
    python tools/sd_batch.py --frames head_00 head_01 head_02 --out dist/sd_out

前提：E:\\sd-webui 已用 --api 启动，ControlNet 扩展加载了 canny/lineart 模型。
"""

import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.request

API = "http://127.0.0.1:7860"
ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "art", "heads_upright")

PROMPT = (
    "a fluffy long-haired grey and white cat head, charcoal-grey mask over ears and forehead, "
    "white blaze down the nose bridge, white chin, amber orange eyes, slightly grumpy flat face, "
    "hand-inked black outlines, flat muted colors, cross-hatch shading, "
    "Don't Starve style 2D game sprite, head only, plain white background, no body"
)
NEGATIVE = (
    "photo, photorealistic, 3d render, soft airbrush, glow, blurry, extra ears, body, paws, "
    "background scenery, text, watermark, frame, circle border"
)


def b64(png_bytes):
    return base64.b64encode(png_bytes).decode("ascii")


def post(path, payload, timeout=600):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def make_square(im, size=512, bg=(255, 255, 255)):
    from PIL import Image
    im = im.convert("RGBA")
    canvas = Image.new("RGBA", (size, size), bg + (255,))
    scale = min((size * 0.92) / im.width, (size * 0.92) / im.height)
    im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return canvas.convert("RGB")


def run_frame(name, out_dir, module, model, weight, denoise, steps, seed):
    from PIL import Image

    src = os.path.join(ART, name if name.endswith(".png") else name + ".png")
    if not os.path.exists(src):
        print(f"[skip] {src} 不存在")
        return None

    base = make_square(Image.open(src), 512)
    buf = io.BytesIO()
    base.save(buf, format="PNG")

    payload = {
        "init_images": [b64(buf.getvalue())],
        "prompt": PROMPT,
        "negative_prompt": NEGATIVE,
        "steps": steps,
        "sampler_name": "DPM++ 2M Karras",
        "cfg_scale": 7,
        "width": 512,
        "height": 512,
        "denoising_strength": denoise,
        "seed": seed,
        "resize_mode": 0,
        "alwayson_scripts": {
            "controlnet": {
                "args": [{
                    "enabled": True,
                    "image": b64(buf.getvalue()),
                    "module": module,
                    "model": model,
                    "weight": weight,
                    "resize_mode": "Crop and Resize",
                    "lowvram": False,
                    "processor_res": 512,
                    "threshold_a": 100,
                    "threshold_b": 200,
                    "guidance_start": 0.0,
                    "guidance_end": 1.0,
                    "control_mode": "Balanced",
                    "pixel_perfect": True,
                }]
            }
        },
    }

    t0 = time.time()
    r = post("/sdapi/v1/img2img", payload)
    dt = time.time() - t0
    out = os.path.join(out_dir, os.path.basename(src))
    with open(out, "wb") as f:
        f.write(base64.b64decode(r["images"][0]))
    print(f"[ok] {os.path.basename(src)} -> {out}  ({dt:.1f}s)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", nargs="+", required=True)
    ap.add_argument("--out", default=os.path.join("dist", "sd_out"))
    ap.add_argument("--module", default="canny")
    ap.add_argument("--model", default="canny")
    ap.add_argument("--weight", type=float, default=0.85)
    ap.add_argument("--denoise", type=float, default=0.5)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1234)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for name in args.frames:
        try:
            run_frame(name, args.out, args.module, args.model, args.weight, args.denoise, args.steps, args.seed)
        except Exception as e:
            print(f"[fail] {name}: {e}")


if __name__ == "__main__":
    sys.exit(main())
