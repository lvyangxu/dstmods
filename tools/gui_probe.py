"""DST/桌面 GUI 探测与点击（带鼠标准星，自校准坐标）。

核心思路：**不再猜缩放系数**。
    1. probe：截窗口 + 在鼠标真实位置画十字准星 + 打印 origin
       origin = 光标屏幕坐标 - 光标在图里的坐标   ← 实测出来的，不是假设的
    2. click：给"图里的坐标"，用 origin 换算成屏幕坐标后点击

因为准星就画在图里，我可以直接看图确认"鼠标在这儿"，
然后在**同一张图**里量目标位置，误差为零。

用法：
    python tools/gui_probe.py                        # 截 DST 窗口，输出 probe.png + origin
    python tools/gui_probe.py --title "xx" --out a.png
    python tools/gui_click.py 700 285                # 点击图坐标 (700,285)
    python tools/gui_click.py 700 285 --double       # 双击
    python tools/gui_click.py 100 100 --drag 700 500 # 从 (100,100) 拖到 (700,500)

所有坐标都是"窗口截图内的像素坐标"（左上角为 0,0）。
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dist", "gui_state.json")
STATE = os.path.abspath(STATE)


def find_window(title_part="Don't Starve Together", min_width=0):
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, lparam):
        if user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, buf, n + 1)
                if title_part in buf.value:
                    r = wt.RECT()
                    user32.GetWindowRect(h, ctypes.byref(r))
                    if r.right - r.left >= min_width:
                        found.append(h)
        return True

    user32.EnumWindows(cb, 0)
    if not found:
        return None
    # 取面积最大的那个（可能有隐藏小窗）
    def area(h):
        r = wt.RECT()
        user32.GetWindowRect(h, ctypes.byref(r))
        return (r.right - r.left) * (r.bottom - r.top)
    return max(found, key=area)


def rect_of(h):
    r = wt.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def cursor_pos():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def force_foreground(h):
    if user32.GetForegroundWindow() == h:
        return True
    cur = ctypes.windll.kernel32.GetCurrentThreadId()
    fg = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if tid and tid != cur:
        attached = bool(user32.AttachThreadInput(tid, cur, True))
    try:
        user32.ShowWindow(h, 9)
        user32.BringWindowToTop(h)
        user32.SetForegroundWindow(h)
    finally:
        if attached:
            user32.AttachThreadInput(tid, cur, False)
    time.sleep(0.35)
    return user32.GetForegroundWindow() == h


def do_probe(args):
    from PIL import Image, ImageDraw, ImageGrab

    h = find_window(args.title, args.min_width)
    if h is None:
        print("没找到窗口:", args.title)
        return 1

    if args.focus:
        force_foreground(h)
        time.sleep(args.settle)

    L, T, R, B = rect_of(h)
    cx, cy = cursor_pos()

    img = ImageGrab.grab(bbox=(L, T, R, B), all_screens=True).convert("RGB")
    W, H = img.size

    # 光标在"图内"的坐标
    ix, iy = cx - L, cy - T
    draw = ImageDraw.Draw(img)
    if 0 <= ix < W and 0 <= iy < H:
        draw.line([(ix - 40, iy), (ix + 40, iy)], fill=(0, 255, 0), width=3)
        draw.line([(ix, iy - 40), (ix, iy + 40)], fill=(0, 255, 0), width=3)
        draw.ellipse([(ix - 8, iy - 8), (ix + 8, iy + 8)], outline=(255, 0, 0), width=3)
        draw.text((ix + 46, iy - 28), "CURSOR %d,%d" % (ix, iy), fill=(0, 255, 0))
    else:
        draw.text((10, 10), "CURSOR OUTSIDE WINDOW (%d,%d)" % (ix, iy), fill=(255, 0, 0))

    # 左上角标注原点，方便肉眼核对
    draw.text((6, 6), "origin=(%d,%d)  img=%dx%d" % (L, T, W, H), fill=(255, 255, 0))

    out = args.out
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    img.save(out)

    state = {
        "origin_x": L, "origin_y": T,
        "cursor_screen": [cx, cy],
        "cursor_img": [ix, iy],
        "img_size": [W, H],
        "hwnd": h,
        "screenshot": os.path.abspath(out),
    }
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    print("origin = (%d, %d)" % (L, T))
    print("cursor: screen=(%d,%d)  img=(%d,%d)" % (cx, cy, ix, iy))
    print("img = %dx%d -> %s" % (W, H, out))
    print("state -> %s" % STATE)
    return 0


def load_state():
    if not os.path.exists(STATE):
        raise SystemExit("没有 state，先跑一次 gui_probe.py")
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def img_to_screen(st, ix, iy):
    return st["origin_x"] + int(round(ix)), st["origin_y"] + int(round(iy))




# ---- SendInput（绝对坐标，游戏 bot 常用；比 SetCursorPos/mouse_event 更接近真实输入）----
class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("pad", ctypes.c_byte * 40)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


MIF_ABS = 0x8000
MIF_MOVE = 0x0001
MIF_LDOWN = 0x0002
MIF_LUP = 0x0004


def _send_mouse(flags, dx=0, dy=0):
    inp = _INPUT()
    inp.type = 0                       # INPUT_MOUSE
    inp.mi.dx = int(dx)
    inp.mi.dy = int(dy)
    inp.mi.mouseData = 0
    inp.mi.dwFlags = flags
    inp.mi.time = 0
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def sendinput_move_abs(x, y):
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    nx = int(round(x * 65535.0 / max(1, sw - 1)))
    ny = int(round(y * 65535.0 / max(1, sh - 1)))
    _send_mouse(MIF_MOVE | MIF_ABS, nx, ny)
    time.sleep(0.05)


def sendinput_click(x, y, double=False, hold=1.2):
    sendinput_move_abs(x, y)
    time.sleep(0.20)
    _send_mouse(MIF_LDOWN); time.sleep(0.09); _send_mouse(MIF_LUP)
    if double:
        time.sleep(0.10); _send_mouse(MIF_LDOWN); time.sleep(0.09); _send_mouse(MIF_LUP)
    time.sleep(hold)

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


def rel_move_to(x, y, settle=0.25, tol=6, max_iter=12):
    """闭环相对移动：用 mouse_event(MOVE) 产生 RawInput，边移边量，直到落点准确。

    为什么闭环：系统开了鼠标加速时，相对位移会被放大（实测 2 倍），
    一次性计算必然过冲；每次按剩余误差补，几轮就收敛。
    """
    for it in range(max_iter):
        cx, cy = cursor_pos()
        dx, dy = int(round(x)) - cx, int(round(y)) - cy
        if abs(dx) <= tol and abs(dy) <= tol:
            break
        # 大位移先分步，小位移一次到位
        n = 1 if max(abs(dx), abs(dy)) <= 120 else 4
        for i in range(n):
            mx = dx if n == 1 else dx // n
            my = dy if n == 1 else dy // n
            user32.mouse_event(MOUSEEVENTF_MOVE, mx, my, 0, 0)
            time.sleep(0.010)
        time.sleep(0.030)
    cx, cy = cursor_pos()
    print("  cursor landed (%d,%d) target (%d,%d) err=(%d,%d)" % (
        cx, cy, int(x), int(y), cx - int(x), cy - int(y)))
    time.sleep(settle)


def click_at(x, y, double=False, hold=1.2, move_settle=0.25, use_rel=True):
    sendinput_click(int(x), int(y), double=double, hold=hold)


def locate_hwnd():
    st = load_state()
    return st.get("hwnd", 0)


def do_click(args):
    st = load_state()
    if args.reprobe:
        do_probe(argparse.Namespace(title=args.title, min_width=0, out=args.reprobe,
                                    focus=True, settle=0.6))
        st = load_state()

    h = st["hwnd"]
    if user32.IsWindow(h) and args.focus:
        force_foreground(h)
        time.sleep(0.3)

    x, y = img_to_screen(st, args.x, args.y)
    print("click img(%d,%d) -> screen(%d,%d) rel=%s" % (args.x, args.y, x, y, not args.absolute))
    click_at(x, y, double=args.double, hold=args.hold,
             move_settle=args.move_settle, use_rel=(not args.absolute))
    return 0


def do_drag(args):
    st = load_state()
    h = st["hwnd"]
    if user32.IsWindow(h) and args.focus:
        force_foreground(h)
        time.sleep(0.3)
    x1, y1 = img_to_screen(st, args.x, args.y)
    x2, y2 = img_to_screen(st, args.darg[0], args.darg[1])
    print("drag (%d,%d) -> (%d,%d)" % (x1, y1, x2, y2))
    user32.SetCursorPos(x1, y1)
    time.sleep(0.35)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.30)
    steps = 14
    for i in range(1, steps + 1):
        user32.SetCursorPos(x1 + (x2 - x1) * i // steps, y1 + (y2 - y1) * i // steps)
        time.sleep(0.05)
    time.sleep(0.25)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.8)
    return 0


def main():
    ap = argparse.ArgumentParser(description="GUI 探测/点击（带鼠标准星自校准）")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("probe", help="截图并标注鼠标位置")
    p.add_argument("--title", default="Don't Starve Together")
    p.add_argument("--min-width", type=int, default=0)
    p.add_argument("--out", default=r"E:\dev\dstmods\dist\probe.png")
    p.add_argument("--no-focus", dest="focus", action="store_false")
    p.add_argument("--settle", type=float, default=0.5)
    p.set_defaults(func=do_probe, focus=True)

    c = sub.add_parser("click", help="按图坐标点击")
    c.add_argument("x", type=int)
    c.add_argument("y", type=int)
    c.add_argument("--double", action="store_true")
    c.add_argument("--hold", type=float, default=1.2, help="点击后等待秒数")
    c.add_argument("--move-settle", type=float, default=0.3)
    c.add_argument("--absolute", action="store_true", help="用 SetCursorPos（默认用相对移动，游戏才认）")
    c.add_argument("--no-focus", dest="focus", action="store_false")
    c.add_argument("--reprobe", default=None, help="点击前先重新截图(给出图片路径)")
    c.add_argument("--title", default="Don't Starve Together")
    c.set_defaults(func=do_click, focus=True)

    d = sub.add_parser("drag", help="按图坐标拖拽")
    d.add_argument("x", type=int)
    d.add_argument("y", type=int)
    d.add_argument("darg", nargs=2, type=int, metavar=("TO_X", "TO_Y"))
    d.add_argument("--no-focus", dest="focus", action="store_false")
    d.set_defaults(func=do_drag, focus=True)

    args = ap.parse_args()
    if not getattr(args, "func", None):
        # 默认行为：probe
        args = ap.parse_args(["probe"])
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
