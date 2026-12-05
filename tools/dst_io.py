"""DST 窗口 I/O（截图 / 键鼠注入），本机实测可用（2026-11-21，build 762172）。

坐标就是截图像素坐标（截图含窗口标题栏，1:1），不需要额外偏移。

    python tools/dst_io.py state                 # 窗口位置/前台状态
    python tools/dst_io.py shot out.png          # 截游戏窗口
    python tools/dst_io.py key down enter        # 按键（见 VK 表）
    python tools/dst_io.py click X Y             # 左键点击窗口内坐标
    python tools/dst_io.py rclick X Y            # 右键
    python tools/dst_io.py hover X Y             # 只移动光标（看 tooltip）
    python tools/dst_io.py focus                 # 游戏切前台
"""

import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # 必须：否则 125% 缩放下坐标全错
except Exception:
    pass

user32 = ctypes.windll.user32
PROC = "dontstarve_steam_x64.exe"

VK = {
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "space": 0x20,
    "backspace": 0x08, "delete": 0x2E,
}
for _ch in "abcdefghijklmnopqrstuvwxyz":
    VK[_ch] = ord(_ch.upper())


def find_game():
    out = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {PROC}", "/FO", "CSV", "/NH"],
        capture_output=True, text=True).stdout
    if "dontstarve" not in out.lower():
        return None
    pid = int(out.split('","')[1].strip('"'))
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, lparam):
        if user32.IsWindowVisible(h):
            p = wt.DWORD()
            user32.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value == pid:
                if user32.IsIconic(h):      # 最小化时 GetWindowRect 是 -25600，先还原
                    user32.ShowWindow(h, 9)
                    time.sleep(0.25)
                r = wt.RECT()
                user32.GetWindowRect(h, ctypes.byref(r))
                if r.right - r.left > 400:
                    found.append((r.right - r.left, h))
        return True

    user32.EnumWindows(cb, 0)
    if not found:
        return None
    found.sort()
    return found[-1][1]


def rect(h):
    r = wt.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def focus(h):
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)
    user32.SetForegroundWindow(h)
    user32.BringWindowToTop(h)
    time.sleep(0.3)
    return user32.GetForegroundWindow() == h


def shot(h, path):
    from PIL import ImageGrab
    l, t, r, b = rect(h)
    img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
    img.save(path)
    return img


def press(h, name):
    vk = VK[name]
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.06)
    user32.keybd_event(vk, 0, 2, 0)
    time.sleep(0.2)


def click(h, px, py, right=False):
    l, t, r, b = rect(h)
    user32.SetCursorPos(l + px, t + py)
    time.sleep(0.3)
    down, up = (0x0008, 0x0010) if right else (0x0002, 0x0004)
    user32.mouse_event(down, 0, 0, 0, 0)
    time.sleep(0.1)
    user32.mouse_event(up, 0, 0, 0, 0)
    time.sleep(0.8)


def main():
    args = sys.argv[1:]
    h = find_game()
    if h is None:
        print("没找到游戏窗口")
        return 1
    if not args or args[0] == "state":
        l, t, r, b = rect(h)
        print(f"hwnd={h} rect=({l},{t},{r},{b}) size={r-l}x{b-t} "
              f"fg={user32.GetForegroundWindow() == h}")
        return 0
    cmd = args[0]
    if cmd == "shot":
        shot(h, args[1])
        print("saved", args[1])
    elif cmd == "key":
        focus(h)
        for name in args[1:]:
            press(h, name)
        print("keys", args[1:])
    elif cmd in ("click", "rclick", "hover"):
        focus(h)
        x, y = int(args[1]), int(args[2])
        if cmd == "hover":
            l, t, r, b = rect(h)
            user32.SetCursorPos(l + x, t + y)
            print("hover")
        else:
            click(h, x, y, right=(cmd == "rclick"))
            print(cmd)
    elif cmd == "focus":
        print("focus", focus(h))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
