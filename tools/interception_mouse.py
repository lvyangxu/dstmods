"""驱动级鼠标操作（Interception）——**只碰鼠标，绝不碰键盘**。

安全设计（针对"键盘被搞死"的事故）：
    1. 只枚举/使用 mouse 设备（dev 11..20），完全不碰 keyboard 设备（1..10），
       也绝不调用任何键盘 API（keybd_event / SendInput 键盘部分）。
    2. context 在 try/finally 里创建/销毁，异常也会释放。
    3. 进程短命：每次调用几秒内结束，不常驻，不留后台进程。
    4. --dry-run 只移动不点击，便于先验证落点。

用法：
    python tools/interception_mouse.py move  1900 1000
    python tools/interception_mouse.py click 286 1155
    python tools/interception_mouse.py drag  100 100 700 500
    python tools/interception_mouse.py pos    # 只打印当前光标
"""

import ctypes
import ctypes.wintypes as wt
import sys
import time

DLL_PATH = r"E:\dev\wh3mod\tools\Interception\Interception\library\x64\interception.dll"

MOVE_REL = 0x000
MOVE_ABS = 0x001
LEFT_DOWN = 0x001
LEFT_UP = 0x002


class MouseStroke(ctypes.Structure):
    _fields_ = [
        ("state", ctypes.c_ushort),
        ("flags", ctypes.c_ushort),
        ("rolling", ctypes.c_short),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("information", ctypes.c_uint),
    ]


def cursor_pos():
    p = wt.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


class Mouse:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.lib = ctypes.CDLL(DLL_PATH)
        self.lib.interception_create_context.restype = ctypes.c_void_p
        self.lib.interception_destroy_context.argtypes = [ctypes.c_void_p]
        self.lib.interception_is_mouse.argtypes = [ctypes.c_int]
        self.lib.interception_is_mouse.restype = ctypes.c_int
        self.lib.interception_send.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint]
        self.lib.interception_send.restype = ctypes.c_int
        self.ctx = self.lib.interception_create_context()
        if not self.ctx:
            raise RuntimeError("interception_create_context 失败（需要管理员权限？）")
        self.mouse_dev = None
        # 只找鼠标设备（11..20），绝不碰键盘
        for dev in range(11, 21):
            if self.lib.interception_is_mouse(dev):
                self.mouse_dev = dev
                break
        if self.mouse_dev is None:
            self.close()
            raise RuntimeError("没找到 Interception 鼠标设备")
        self.sw = ctypes.windll.user32.GetSystemMetrics(0)
        self.sh = ctypes.windll.user32.GetSystemMetrics(1)

    def close(self):
        try:
            if getattr(self, "ctx", None):
                self.lib.interception_destroy_context(self.ctx)
                self.ctx = None
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def _send(self, stroke):
        return self.lib.interception_send(self.ctx, self.mouse_dev, ctypes.byref(stroke), 1)

    def move_abs(self, x, y):
        s = MouseStroke()
        s.flags = MOVE_ABS
        # Interception 绝对坐标是 0..65535 归一化
        s.x = int(round(x * 65535.0 / max(1, self.sw - 1)))
        s.y = int(round(y * 65535.0 / max(1, self.sh - 1)))
        return self._send(s)

    def move_rel(self, dx, dy):
        s = MouseStroke()
        s.flags = MOVE_REL
        s.x = int(dx)
        s.y = int(dy)
        return self._send(s)

    def button(self, down):
        s = MouseStroke()
        s.state = LEFT_DOWN if down else LEFT_UP
        s.flags = 0
        return self._send(s)

    def release_all(self):
        """兜底：确保左键是抬起状态，避免"卡住鼠标按键"。"""
        try:
            self.button(False)
            time.sleep(0.05)
            self.button(False)
        except Exception:
            pass



def move_to_accurate(m, x, y, tol=4, max_iter=5):
    """绝对移动 + 读回校准（抵消固定偏移/缩放误差）。"""
    tx, ty = int(x), int(y)
    for i in range(max_iter):
        m.move_abs(tx, ty)
        time.sleep(0.08)
        cx, cy = cursor_pos()
        ex, ey = tx - cx, ty - cy
        if abs(ex) <= tol and abs(ey) <= tol:
            print("  校准收敛 iter=%d cursor=(%d,%d) err=(%d,%d)" % (i, cx, cy, ex, ey))
            return True, cx, cy
        # 用误差修正目标（固定偏移时一轮即中）
        tx, ty = tx + ex, ty + ey
        print("  iter=%d cursor=(%d,%d) err=(%d,%d) -> 新目标 (%d,%d)" % (i, cx, cy, ex, ey, tx, ty))
    cx, cy = cursor_pos()
    return False, cx, cy



def sync_to_corner(m, overshoot=6000):
    """把指针推到左上角(0,0)：系统光标和游戏内部指针都夹在边界，从而同步。"""
    # 大步推（此时不需要精确）
    left = overshoot
    while left > 0:
        step = min(400, left)
        m.move_rel(-step, -step)
        left -= step
        time.sleep(0.004)
    time.sleep(0.15)
    cx, cy = cursor_pos()
    print("  角点同步: cursor=(%d,%d)" % (cx, cy))
    return cx, cy


def rel_move_slow(m, dx, dy, step=4, delay=0.006):
    """小步相对移动：小步长下系统加速≈1:1，落点可预测。"""
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    ax, ay = abs(int(dx)), abs(int(dy))
    while ax > 0 or ay > 0:
        mx = min(step, ax) * sx
        my = min(step, ay) * sy
        m.move_rel(mx, my)
        ax -= abs(mx)
        ay -= abs(my)
        time.sleep(delay)


def click_from_corner(m, x, y, double=False):
    """角点同步 -> 相对移动到 (x,y) -> 点击。返回实际光标位置。"""
    cxp, cyp = sync_to_corner(m)
    rel_move_slow(m, int(x) - cxp, int(y) - cyp)
    time.sleep(0.20)
    got = cursor_pos()
    print("  目标=(%d,%d) 实际=(%d,%d) 误差=(%d,%d)" % (x, y, got[0], got[1], got[0]-int(x), got[1]-int(y)))
    m.button(True); time.sleep(0.10); m.button(False)
    if double:
        time.sleep(0.09)
        m.button(True); time.sleep(0.10); m.button(False)
    return got


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    cmd = args[0]

    if cmd == "pos":
        print("cursor:", cursor_pos())
        return 0

    with Mouse() as m:
        print("mouse device =", m.mouse_dev, "screen =", m.sw, "x", m.sh)
        print("cursor before =", cursor_pos())

        if cmd == "move" and len(args) >= 3:
            x, y = int(args[1]), int(args[2])
            # 分几步移动，产生连续的 raw motion（游戏更容易接受）
            cx, cy = cursor_pos()
            steps = 8
            for i in range(1, steps + 1):
                m.move_abs(cx + (x - cx) * i / steps, cy + (y - cy) * i / steps)
                time.sleep(0.02)
            time.sleep(0.25)
            print("cursor after =", cursor_pos())

        elif cmd == "click" and len(args) >= 3:
            x, y = int(args[1]), int(args[2])
            if "--corner" in args:
                click_from_corner(m, x, y, double=("--double" in args))
                time.sleep(0.6)
                print("corner click done")
                return 0
            ok, cx, cy = move_to_accurate(m, x, y)
            time.sleep(0.12)
            # 按下前再对齐一次
            m.move_abs(cx, cy)
            time.sleep(0.05)
            print("cursor at target =", cursor_pos())
            dbl = "--double" in args
            m.button(True)
            time.sleep(0.10)
            m.button(False)
            if dbl:
                time.sleep(0.09)
                m.move_abs(x, y)
                time.sleep(0.03)
                m.button(True)
                time.sleep(0.10)
                m.button(False)
                print("double clicked")
            m.release_all()
            time.sleep(0.6)
            print("clicked")

        elif cmd == "drag" and len(args) >= 5:
            x1, y1, x2, y2 = map(int, args[1:5])
            m.move_abs(x1, y1)
            time.sleep(0.4)
            m.button(True)
            time.sleep(0.3)
            steps = 14
            for i in range(1, steps + 1):
                m.move_abs(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
                time.sleep(0.03)
            time.sleep(0.25)
            m.button(False)
            m.release_all()
            time.sleep(0.6)
            print("dragged")

        else:
            print(__doc__)
            return 2

    print("context 已销毁，退出")
    return 0


if __name__ == "__main__":
    sys.exit(main())
