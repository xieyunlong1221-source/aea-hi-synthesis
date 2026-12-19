"""aea_drive.py — Aspen Energy Analyzer V14 桌面自动化驱动（agent-desktop + Win32）

实测环境：Windows 10/11 200% DPI（物理 2880x1800）、AEA V14（concepts.exe）、
agent-desktop v2.7（vercel-labs，CLI 在 WorkBuddy node 目录下）。
用法：
    from aea_drive import *
    info = launch(r"...\\v16_aea.hch")        # 启动并等主窗口
    ref  = find_ref(info["win_id"], "treeitem", "Case 1")
    click_ref(info["win_id"], "Case 1")
    right_click_ref(info["win_id"], "Case 1")
    press(0x28); press(0x0D)
"""
import ctypes
import json
import os
import subprocess
import time
from ctypes import wintypes as WT

AD = r"D:\WorkBuddyData\.workbuddy\binaries\node\versions\22.23.4-6\agent-desktop.cmd"
AEA_EXE = r"D:\aspen v14\AspenONE V14.0\6\Aspen Energy Analyzer V14.0\concepts.exe"

u = ctypes.windll.user32
k = ctypes.windll.kernel32
u.SetProcessDPIAware()


# ---------------------------------------------------------------- agent-desktop
def ad(*args, timeout=60):
    """调 agent-desktop，返回解析后的 JSON（失败时带 raw/err）。"""
    r = subprocess.run(["cmd", "/c", AD, *args], capture_output=True, text=True, timeout=timeout)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"ok": False, "raw": r.stdout[:2000], "err": r.stderr[:2000]}


def list_windows(app="concepts"):
    r = ad("list-windows", "--app", app)
    return r.get("data", []) if r.get("ok") else []


def wait_window(title_contains=None, pid=None, timeout=30, interval=0.5):
    """等某个窗口出现，返回窗口 dict（id/title/bounds/pid）。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        for w in list_windows():
            if pid is not None and w.get("pid") != pid:
                continue
            if title_contains and title_contains not in (w.get("title") or ""):
                continue
            return w
        time.sleep(interval)
    return None


def launch(hch, timeout=40):
    """启动 AEA 并打开 .hch；返回主窗口 dict（含 win_id 键）。"""
    subprocess.Popen([AEA_EXE, hch])
    w = wait_window(title_contains=os.path.basename(hch), timeout=timeout)
    if not w:
        raise RuntimeError("AEA window not found: %s" % hch)
    w = dict(w)
    w["win_id"] = w.get("id")
    return w


def snapshot(win_id, interactive=True, bounds=False, compact=True):
    args = ["snapshot", "--window-id", win_id]
    if interactive:
        args.append("-i")
    if compact:
        args.append("--compact")
    if bounds:
        args.append("--include-bounds")
    r = ad(*args)
    return r.get("data", {}).get("tree", {}) if r.get("ok") else {}


def set_value(win_id, text, value=None):
    """在当前快照中找第一个 textfield / edit，写入 value（默认等于 text）。"""
    tree = snapshot(win_id, compact=False)
    hit = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") in ("textfield", "edit") and (not hit):
                hit.append(n.get("ref_id"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    if not hit:
        return None
    return ad("set-value", hit[0], value if value is not None else text)


def find_ref(win_id, role, name):
    """在窗口的交互树里按 (role, name) 找 ref_id。"""
    tree = snapshot(win_id)
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == role and n.get("name") == name:
                out.append(n.get("ref_id"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    return out[0] if out else None


def find_ref_contains(win_id, role, sub):
    tree = snapshot(win_id)
    out = []

    def walk(n):
        if isinstance(n, dict):
            nm = n.get("name") or ""
            if n.get("role") == role and sub in str(nm):
                out.append(n.get("ref_id"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    return out


def names_of(win_id, role=None, compact=False):
    tree = snapshot(win_id, compact=compact)
    out = []

    def walk(n):
        if isinstance(n, dict):
            if role is None or n.get("role") == role:
                out.append((n.get("role"), n.get("name"), n.get("ref_id")))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    return out


def click_ref(win_id, role, name=None, headed=False):
    tree = snapshot(win_id)
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == role and (name is None or n.get("name") == name):
                out.append(n.get("ref_id"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    if not out:
        return None
    args = ["click", out[0]]
    if headed:
        args.append("--headed")
    return ad(*args)


def right_click_ref(win_id, role, name, headed=True):
    tree = snapshot(win_id)
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == role and n.get("name") == name:
                out.append(n.get("ref_id"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    if not out:
        return None
    args = ["right-click", out[0]]
    if headed:
        args.append("--headed")
    return ad(*args)


def menu_items(app="concepts"):
    """返回当前弹出菜单的 menuitem 列表 [(native_id, bounds)]，没有则 []。"""
    r = ad("snapshot", "--surface", "menu", "--app", app, "-i", "--compact", "--include-bounds")
    if not r.get("ok"):
        return []
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == "menuitem":
                out.append((n.get("native_id"), n.get("bounds")))
            for c in n.get("children") or []:
                walk(c)

    walk(r.get("data", {}).get("tree", {}))
    return out


# ---------------------------------------------------------------- Win32 输入
def key(vk, up=False):
    u.keybd_event(vk, 0, 2 if up else 0, 0)


def tap(vk, dt=0.12):
    key(vk)
    time.sleep(0.05)
    key(vk, True)
    time.sleep(dt)


def type_unicode(text, gap=0.02):
    """用 SendInput + KEYEVENTF_UNICODE 输入任意字符（绕过键盘布局/剪贴板）。"""
    class KI(ctypes.Structure):
        _fields_ = [("wVk", WT.WORD), ("wScan", WT.WORD), ("dwFlags", WT.DWORD),
                    ("time", WT.DWORD), ("dwExtraInfo", ctypes.c_void_p)]

    class INP(ctypes.Structure):
        _fields_ = [("type", WT.DWORD), ("ki", KI), ("pad", ctypes.c_byte * 8)]

    for ch in text:
        for fl in (4, 6):
            i = INP()
            i.type = 1
            i.ki.wScan = ord(ch)
            i.ki.dwFlags = fl
            u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INP))
            time.sleep(gap)


def select_all():
    key(0x11); tap(0x41); key(0x11, True)


def move_click(x, y, hold=0.08):
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.15)
    u.mouse_event(2, 0, 0, 0, 0)
    time.sleep(hold)
    u.mouse_event(4, 0, 0, 0, 0)


def bring_to_front(h):
    """把 hwnd 置前：AttachThreadInput 技巧（单纯 SetForegroundWindow 会被前台锁拒绝）。"""
    if not h:
        return False
    if u.GetForegroundWindow() == h:
        return True
    k32 = ctypes.windll.kernel32
    fg = u.GetForegroundWindow()
    tid_fg = u.GetWindowThreadProcessId(fg, None)
    tid_me = k32.GetCurrentThreadId()
    u.AttachThreadInput(tid_me, tid_fg, True)
    try:
        u.BringWindowToTop(h)
        u.SetForegroundWindow(h)
    finally:
        u.AttachThreadInput(tid_me, tid_fg, False)
    return u.GetForegroundWindow() == h


def focus_window(title):
    """置前但不改变最大化/还原状态。
    坑（2026-12-18 实测）：ShowWindow(h, 9)=SW_RESTORE 会把最大化窗口还原成 1080x602，
    后续坐标全部打偏；只在最小化时才还原。"""
    h = u.FindWindowW(None, title)
    if h:
        if u.IsIconic(h):
            u.ShowWindow(h, 9)
        bring_to_front(h)
    return h


def window_rect(h):
    r = WT.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def popup_menu_handle():
    return u.FindWindowW("#32768", None)


def menu_item_rects():
    """返回当前弹出菜单的 (text, index, screen_rect) 列表（Win32 菜单 API）。"""
    mh = popup_menu_handle()
    if not mh:
        return []
    u.SendMessageW.restype = ctypes.c_ssize_t
    u.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    u.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    u.GetMenuItemID.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetMenuItemID.restype = ctypes.c_uint
    u.GetMenuItemRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(WT.RECT)]
    u.GetMenuItemRect.restype = ctypes.c_int
    hm = u.SendMessageW(mh, 0x01E1, 0, 0)
    out = []
    for i in range(u.GetMenuItemCount(ctypes.c_void_p(hm))):
        b = ctypes.create_unicode_buffer(160)
        u.GetMenuStringW(ctypes.c_void_p(hm), i, b, 160, 0x400)
        r = WT.RECT()
        ok = u.GetMenuItemRect(mh, ctypes.c_void_p(hm), i, ctypes.byref(r))
        out.append((b.value, i, (r.left, r.top, r.right, r.bottom) if ok else None,
                    u.GetMenuItemID(ctypes.c_void_p(hm), i)))
    return out


def enum_child_windows(h, visible_only=False):
    out = []
    CB = ctypes.WINFUNCTYPE(WT.BOOL, WT.HWND, WT.LPARAM)

    def cb(c, l):
        if visible_only and not u.IsWindowVisible(c):
            return True
        cl = ctypes.create_unicode_buffer(128)
        t = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(c, cl, 128)
        u.GetWindowTextW(c, t, 256)
        r = WT.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append({"hwnd": c, "cls": cl.value, "text": t.value,
                    "rect": (r.left, r.top, r.right, r.bottom),
                    "visible": bool(u.IsWindowVisible(c))})
        return True

    u.EnumChildWindows(h, CB(cb), 0)
    return out


def dismiss_window(title):
    """按标题抓顶层窗口并关掉（WM_CLOSE）。"""
    h = u.FindWindowW(None, title)
    if h:
        u.PostMessageW(h, 0x0010, 0, 0)
        return True
    return False


def close_app():
    for w in list_windows():
        if w.get("title", "").startswith("v16_aea") or "Aspen Concepts" in w.get("title", ""):
            u.PostMessageW(int(w["id"].split("-")[1]) if False else 0, 0, 0, 0)
    subprocess.run(["taskkill", "/IM", "concepts.exe", "/F"], capture_output=True)
