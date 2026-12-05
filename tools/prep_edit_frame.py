"""把 AI 改尾巴的产出处理成可直接进 build 的帧：扣背景 → 裁到角色 → 按眼睛尺寸缩放到原 build 的比例。"""
import sys

import cv2
import numpy as np


def key_bg(im):
    """从四边泛洪，去掉纯色背景（白或黑）。"""
    h, w = im.shape[:2]
    rgb = im[:, :, :3]
    # 判断背景色：取四角中位数
    corners = np.concatenate([rgb[0:8, 0:8].reshape(-1, 3), rgb[0:8, -8:].reshape(-1, 3),
                              rgb[-8:, 0:8].reshape(-1, 3), rgb[-8:, -8:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    dist = np.abs(rgb.astype(int) - bg).max(axis=2)
    near = (dist < 40).astype(np.uint8)
    # 只保留与边界连通的背景
    n, lab = cv2.connectedComponents(near, connectivity=4)
    border_labels = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    border_labels.discard(0)
    bgmask = np.isin(lab, list(border_labels))
    out = im.copy()
    out[bgmask, 3] = 0
    return out


def bbox_of(alpha, thr=8):
    ys, xs = np.where(alpha > thr)
    return xs.min(), ys.min(), xs.max(), ys.max()


def main():
    src, dst, scale = sys.argv[1], sys.argv[2], float(sys.argv[3])
    im = cv2.imread(src, cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    im = key_bg(im)
    x0, y0, x1, y1 = bbox_of(im[:, :, 3])
    crop = im[y0:y1 + 1, x0:x1 + 1]
    nw, nh = max(1, int(round(crop.shape[1] * scale))), max(1, int(round(crop.shape[0] * scale)))
    small = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)
    cv2.imwrite(dst, small)
    print(f"{dst}  {crop.shape[1]}x{crop.shape[0]} -> {nw}x{nh}")


if __name__ == "__main__":
    main()
