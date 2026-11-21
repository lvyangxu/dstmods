"""用 Interception 驱动做"按下-拖动-松开"（驱动级输入，游戏能识别）。

与 dst_driver.py 配合使用：dst_driver 负责找窗口/截图/定位，这个脚本负责真实拖拽。

用法：
    python tools/interception_drag.py X1 Y1 X2 Y2 [steps]
坐标是屏幕物理像素。
"""

import ctypes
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


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def load():
    lib = ctypes.CDLL(DLL_PATH)
    lib.interception_create_context.restype = ctypes.c_void_p
    lib.interception_destroy_context.argtypes = [ctypes.c_void_p]
    lib.interception_is_mouse.argtypes = [ctypes.c_int]
    lib.interception_is_mouse.restype = ctypes.c_int
    lib.interception_send.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint]
    lib.interception_send.restype = ctypes.c_int
    return lib


class Dragger:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.lib = load()
        self.ctx = self.lib.interception_create_context()
        if not self.ctx:
            raise RuntimeError("interception_create_context failed（需要管理员权限）")
        self.mouse = None
        for dev in range(1, 21):
            if self.lib.interception_is_mouse(dev):
                self.mouse = dev
                break
        if self.mouse is None:
            raise RuntimeError("没有找到 Interception 鼠标设备")
        self.screen = (ctypes.windll.user32.GetSystemMetrics(0),
                       ctypes.windll.user32.GetSystemMetrics(1))

    def send(self, stroke):
        return self.lib.interception_send(self.ctx, self.mouse, ctypes.byref(stroke), 1)

    def move_abs(self, x, y):
        sw, sh = self.screen
        s = MouseStroke()
        s.flags = MOVE_ABS
        s.x = int(round(x * 65535.0 / sw))
        s.y = int(round(y * 65535.0 / sh))
        return self.send(s)

    def button(self, down):
        s = MouseStroke()
        s.state = LEFT_DOWN if down else LEFT_UP
        return self.send(s)

    def close(self):
        try:
            self.lib.interception_destroy_context(self.ctx)
        except Exception:
            pass


def drag(x1, y1, x2, y2, steps=14, hold=0.35, step_delay=0.07):
    d = Dragger()
    try:
        d.move_abs(x1, y1)
        time.sleep(hold)
        d.button(True)
        time.sleep(0.25)
        for i in range(1, steps + 1):
            x = x1 + (x2 - x1) * i // steps
            y = y1 + (y2 - y1) * i // steps
            d.move_abs(x, y)
            time.sleep(step_delay)
        time.sleep(0.3)
        d.button(False)
        time.sleep(0.8)
    finally:
        d.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) < 4:
        print(__doc__)
        sys.exit(2)
    x1, y1, x2, y2 = map(int, args[:4])
    steps = int(args[4]) if len(args) > 4 else 14
    drag(x1, y1, x2, y2, steps)
    print("drag sent", (x1, y1), "->", (x2, y2))
