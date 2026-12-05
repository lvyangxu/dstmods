"""往 DST 控制台发命令（本机实测可用，2026-11-21，build 762172）。

为什么要 PostMessage 而不是 keybd_event：
  * `~` 用 keybd_event 会被中文输入法吞掉，控制台打不开；
  * PostMessage(WM_KEYDOWN, VK_OEM_3) 能稳定打开控制台的"日志+输入框"面板；
  * 文本用 WM_CHAR 逐字投递（INPUT 层的输入法不参与），Enter 用 WM_KEYDOWN VK_RETURN。

坑：`"` 会被吃掉（WM_CHAR 34 不生效），所以命令里的字符串一律写 `[[...]]` 长括号。

用法：
    python tools/dst_console.py "print([[hi]])"
    python tools/dst_console.py --batch cmds.txt      # 一行一条，-- 开头是注释

常用命令片段（主机/自己的服务器上打）：
    local c=c_find([[petcat]]) print(c.components.hunger:GetPercent())
    c_give([[meat]], 3)
    local c=c_find([[petcat]]) local x,y,z=c.Transform:GetWorldPosition()
        local m=SpawnPrefab([[meat]]) m.Transform:SetPosition(x+0.5,0,z)
    ThePlayer:PushEvent([[respawnfromghost]], {})      -- 变鬼后自救
    TheFrontEnd.screenstack[1].next_button:onclick()   -- 大厅按钮被手柄模式隐藏时翻页
"""

import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32
PROC = "dontstarve_steam_x64.exe"
VK_OEM_3 = 0xC0
SC_OEM_3 = 0x29
SC_ENTER = 0x1C


def game_hwnd():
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


def _key(h, vk, sc):
    user32.PostMessageW(h, 0x0100, vk, (sc << 16) | 0x00000001)
    time.sleep(0.04)
    user32.PostMessageW(h, 0x0101, vk, 0xC0000001 | (sc << 16))
    time.sleep(0.06)


def _type(h, text):
    for ch in text:
        user32.PostMessageW(h, 0x0102, ord(ch), 1)
        time.sleep(0.02)


def run(cmd, h=None, wait=0.9):
    h = h or game_hwnd()
    if h is None:
        raise SystemExit("没找到游戏窗口")
    user32.SetForegroundWindow(h)
    time.sleep(0.25)
    _key(h, VK_OEM_3, SC_OEM_3)      # 打开控制台日志面板
    time.sleep(0.55)
    _type(h, cmd)
    time.sleep(0.25)
    _key(h, 0x0D, SC_ENTER)          # 执行（面板同时关闭）
    time.sleep(wait)


def main():
    args = sys.argv[1:]
    h = game_hwnd()
    if not args:
        print(__doc__)
        return 2
    if args[0] == "--batch":
        with open(args[1], encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line.strip() or line.lstrip().startswith("--"):
                    continue
                print(">>", line)
                run(line, h)
        return 0
    run(" ".join(args), h)
    print("sent:", " ".join(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
