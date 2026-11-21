import os, sys
import numpy as np
from PIL import Image

def rotate_about(img, angle_deg, pivot):
    w, h = img.size
    px, py = pivot[0] * w, pivot[1] * h
    pad = int(max(w, h) * 0.55)
    canvas = Image.new("RGBA", (w + pad*2, h + pad*2), (0,0,0,0))
    canvas.alpha_composite(img, (pad, pad))
    cx, cy = px + pad, py + pad
    rot = canvas.rotate(angle_deg, resample=Image.BICUBIC, center=(cx, cy))
    return rot, (cx / rot.width, cy / rot.height)

if __name__ == "__main__":
    src, pvx, pvy, prefix = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    angles = [float(a) for a in sys.argv[5].split(",")]
    img = Image.open(src).convert("RGBA")
    piv = None
    for i, ang in enumerate(angles):
        rot, piv = rotate_about(img, ang, (pvx, pvy))
        rot.save(f"{prefix}_{i}.png")
        print(i, ang, rot.size)
    print("PIVOT", round(piv[0],4), round(piv[1],4))
