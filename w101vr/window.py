"""Bring the launcher window to the front.

Wizard101.exe only starts WizardLauncher.exe and exits. Windows does not let such a grandchild take the focus,
so the launcher would open behind the tool's console window. Plain Windows API via ctypes, no extra packages.
"""
import csv
import ctypes
import io
import subprocess
import threading
import time
from ctypes import wintypes

SW_RESTORE = 9
VK_MENU = 0x12
KEYEVENTF_KEYUP = 0x0002
ASFW_ANY = -1


def _pids(exe_name):
    out = subprocess.run(['tasklist', '/fo', 'csv', '/nh', '/fi', f'imagename eq {exe_name}'],
                         capture_output=True, text=True).stdout
    return {int(row[1]) for row in csv.reader(io.StringIO(out)) if len(row) > 1 and row[0].lower() == exe_name.lower()}


def _main_window(pids):
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):  # 4 = GW_OWNER
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            found.append(((r.right - r.left) * (r.bottom - r.top), hwnd))
        return True

    user32.EnumWindows(cb, 0)
    return max(found)[1] if found else None


def activate(hwnd):
    user32 = ctypes.windll.user32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    # a short Alt key press counts as user input, which lets this process hand the focus over
    user32.keybd_event(VK_MENU, 0, 0, 0)
    ok = user32.SetForegroundWindow(hwnd)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    return bool(ok)


def allow_foreground():
    """Call before starting the launcher: lets the process it starts take the focus by itself."""
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(ASFW_ANY)
    except (AttributeError, OSError):
        pass


def bring_to_front_later(exe_name='WizardLauncher.exe', timeout=60):
    """Wait (in the background) for the launcher's window and activate it once."""
    def run():
        end = time.time() + timeout
        while time.time() < end:
            try:
                hwnd = _main_window(_pids(exe_name))
                if hwnd:
                    time.sleep(1)  # let it finish drawing
                    activate(hwnd)
                    return
            except OSError:
                return
            time.sleep(1)
    threading.Thread(target=run, daemon=True).start()
