"""An Unreal test window onto the monitor (SPECS 7.20): waits for the process's window, maximizes it, brings it to the
front and says whether it really is what the monitor shows.

    python tools/unreal/window.py <process id>
"""
import ctypes
import sys
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()  # sizes in real pixels, whatever Windows' scaling is
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.restype = wintypes.HWND


def window_of(pid):
    found = []

    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            name = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, name, 64)
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if name.value == "UnrealWindow" and rect.right - rect.left > 600:  # not a splash or a notice
                found.append(hwnd)
        return True

    user32.EnumWindows(EnumProc(each), 0)
    return found[0] if found else None


def front(hwnd):
    if user32.GetWindowLongW(hwnd, -16) & 0x00C00000 == 0x00C00000:  # it has a title bar: not full screen already
        user32.ShowWindow(hwnd, 3)  # maximized
    for order in (-1, -2):  # on top, then an ordinary window again, so it can be covered when Nez wants
        user32.SetWindowPos(hwnd, wintypes.HWND(order), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
    user32.SetForegroundWindow(hwnd)


def report(hwnd):
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    middle = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
    seen = user32.GetAncestor(user32.WindowFromPoint(middle), 2) == hwnd
    return (f"WINDOW {rect.right - rect.left} x {rect.bottom - rect.top} at {rect.left},{rect.top}: "
            + ("on the monitor, in front" if seen else "NOT in front on the monitor"))


def show(pid, running=lambda: True, wait=180):
    """Returns the report's line; None if the process never opened a window."""
    end = time.time() + wait
    while running() and time.time() < end:
        hwnd = window_of(pid)
        if hwnd:
            front(hwnd)
            time.sleep(8)  # it resizes while loading: again, then look
            hwnd = window_of(pid)
            if hwnd:
                front(hwnd)
                time.sleep(1)
                return report(hwnd)
        time.sleep(1)
    return None


if __name__ == "__main__":
    print(show(int(sys.argv[1])) or "WINDOW none appeared", flush=True)
