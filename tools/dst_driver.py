"""饥荒自动化驱动：DPI 感知 + 遮挡检测 + 安全点击 + 截图/模板匹配。

用途：让 agent 能可靠地操作 DST 窗口（菜单、进档、拾取、拖拽验证），
而不是盲发点击。

命令行：
    python tools/dst_driver.py state            # 打印窗口/前台/是否被遮挡
    python tools/dst_driver.py shot out.png     # 截游戏窗口
    python tools/dst_driver.py click X Y        # 安全点击窗口内坐标
    python tools/dst_driver.py drag X1 Y1 X2 Y2 # 安全拖拽
    python tools/dst_driver.py space            # 空格（自动拾取最近物品）
    python tools/dst_driver.py focus            # 把游戏切前台
"""

import ctypes
import ctypes.wintypes as wt
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

GAME_TITLE = "Don't Starve Together"


def find_game(min_width=3000):
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, lparam):
        if user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, buf, n + 1)
                if GAME_TITLE in buf.value:
                    r = wt.RECT()
                    user32.GetWindowRect(h, ctypes.byref(r))
                    if r.right - r.left >= min_width:
                        found.append(h)
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def game_rect(h):
    r = wt.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def focus_game(h, tries=3):
    for _ in range(tries):
        if user32.IsIconic(h):
            user32.ShowWindow(h, 9)
        user32.SetForegroundWindow(h)
        user32.BringWindowToTop(h)
        time.sleep(0.35)
        if user32.GetForegroundWindow() == h:
            return True
    return user32.GetForegroundWindow() == h


def window_at(x, y):
    """返回 (hwnd, title)：该屏幕点最上层的窗口。"""
    pt = wt.POINT(x, y)
    hwnd = user32.WindowFromPoint(pt)
    hwnd_root = user32.GetAncestor(hwnd, 2) if hwnd else 0  # GA_ROOT
    n = user32.GetWindowTextLengthW(hwnd_root)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd_root, buf, n + 1)
    return hwnd_root, buf.value


def is_point_free(h, x, y):
    """该点是否属于游戏窗口（没被别的窗口挡住）。"""
    top, _ = window_at(x, y)
    return top == h or user32.GetAncestor(top, 2) == h


def ensure_clickable(h, sx, sy, retries=4):
    """确保 (sx, sy) 可点：把游戏切前台、必要时最小化遮挡窗口。"""
    for _ in range(retries):
        focus_game(h)
        if is_point_free(h, sx, sy):
            return True
        top, title = window_at(sx, sy)
        if top and top != h:
            print(f"被窗口遮挡: {top} | {title[:40]} -> 最小化")
            user32.ShowWindow(top, 6)
            time.sleep(0.4)
        else:
            time.sleep(0.3)
    return is_point_free(h, sx, sy)


def click(h, px, py, wait=0.8):
    l, t, r, b = game_rect(h)
    sx, sy = l + px, t + py
    if not ensure_clickable(h, sx, sy):
        print("点击取消：目标点被遮挡")
        return False
    user32.SetCursorPos(sx, sy)
    time.sleep(0.25)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.12)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)
    return True


def drag(h, x1, y1, x2, y2, steps=12):
    l, t, r, b = game_rect(h)
    if not ensure_clickable(h, l + x1, t + y1):
        print("拖拽取消：起点被遮挡")
        return False
    user32.SetCursorPos(l + x1, t + y1)
    time.sleep(0.45)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.35)
    for i in range(1, steps + 1):
        user32.SetCursorPos(l + x1 + (x2 - x1) * i // steps, t + y1 + (y2 - y1) * i // steps)
        time.sleep(0.06)
    time.sleep(0.35)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.2)
    return True


def press_space(h):
    focus_game(h)
    time.sleep(0.3)
    user32.keybd_event(0x20, 0, 0, 0)
    time.sleep(0.1)
    user32.keybd_event(0x20, 0, 2, 0)
    time.sleep(1.5)


def shot(h, path):
    from PIL import ImageGrab
    l, t, r, b = game_rect(h)
    img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
    img.save(path)
    return img


def find_hud_coin(h, icon_path=r"E:\dev\dstmods\pet-cat\images\inventoryimages\petcat_token.png",
                  region=(2900, 0, None, 900)):
    """在 HUD 区域做模板匹配，返回窗口内坐标 (x, y, score) 或 None。"""
    import numpy as np
    import cv2
    from PIL import Image

    img = shot(h, r"E:\dev\dstmods\dist\_tmp_probe.png").convert("RGB")
    scene = np.asarray(img)
    icon = Image.open(icon_path).convert("RGB")

    best = None
    for size in (40, 46, 52, 58, 64, 70):
        tmpl = np.asarray(icon.resize((size, size), Image.LANCZOS))
        res = cv2.matchTemplate(scene, tmpl, cv2.TM_CCOEFF_NORMED)
        mask = np.zeros_like(res)
        x0, y0, x1, y1 = region
        x1 = x1 or res.shape[1]
        y1 = y1 or res.shape[0]
        mask[y0:y1, x0:x1] = 1
        res = res * mask
        _, maxv, _, maxloc = cv2.minMaxLoc(res)
        if best is None or maxv > best[0]:
            best = (maxv, maxloc, size)

    score, loc, size = best
    if score < 0.4:
        return None
    return loc[0] + size // 2, loc[1] + size // 2, score


def main():
    args = sys.argv[1:]
    h = find_game()
    if h is None:
        print("没找到游戏窗口")
        return 1

    if not args or args[0] == "state":
        l, t, r, b = game_rect(h)
        fg = user32.GetForegroundWindow()
        print(f"hwnd={h} rect=({l},{t},{r},{b}) size={r-l}x{b-t}")
        print(f"foreground={fg} (game={fg == h})")
        cx, cy = (l + r) // 2, (t + b) // 2
        top, title = window_at(cx, cy)
        print(f"窗口中心最上层: {top} | {title[:40]} | 属于游戏={top == h}")
        return 0

    cmd = args[0]
    try:
        if cmd == "shot" and len(args) >= 2:
            shot(h, args[1])
            print("saved", args[1])
        elif cmd == "click" and len(args) >= 3:
            ok = click(h, int(args[1]), int(args[2]))
            print("click", "ok" if ok else "blocked")
        elif cmd == "drag" and len(args) >= 5:
            ok = drag(h, int(args[1]), int(args[2]), int(args[3]), int(args[4]))
            print("drag", "ok" if ok else "blocked")
        elif cmd == "space":
            press_space(h)
            print("space ok")
        elif cmd == "focus":
            print("focus", focus_game(h))
        elif cmd == "coin":
            got = find_hud_coin(h)
            print("hud coin:", got)
        else:
            print(__doc__)
            return 2
    except Exception as e:
        print("error:", e)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
