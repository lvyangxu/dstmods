"""把 DeepSeek Harness 窗口切到前台，作为「任务跑完了」的可见信号。

用法：
    python tools/focus_dsh.py            # 直接切前台
    python tools/focus_dsh.py --list     # 只列出匹配到的窗口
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

MATCH = ("deepseek harness", "dsh")


def list_windows():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, lparam):
        if user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, buf, n + 1)
                found.append((h, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return found


def find_dsh():
    for h, title in list_windows():
        low = title.lower()
        if any(m in low for m in MATCH):
            return h, title
    return None, None


def force_foreground(hwnd):
    """SetForegroundWindow 常被前台锁拒绝，这里用 AttachThreadInput 绕过。"""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    else:
        user32.ShowWindow(hwnd, 5)  # SW_SHOW

    fg = user32.GetForegroundWindow()
    if fg == hwnd:
        return True

    cur_tid = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0

    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(user32.AttachThreadInput(fg_tid, cur_tid, True))

    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetActiveWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(fg_tid, cur_tid, False)

    time.sleep(0.4)
    return user32.GetForegroundWindow() == hwnd


def main():
    args = sys.argv[1:]
    hwnd, title = find_dsh()
    if hwnd is None:
        print("没有找到 DeepSeek Harness 窗口")
        for h, t in list_windows():
            if t:
                print("  ", h, t[:60])
        return 1

    if "--list" in args:
        print("找到:", hwnd, title)
        return 0

    ok = force_foreground(hwnd)
    print(f"focus_ok={ok} hwnd={hwnd} title={title}")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
