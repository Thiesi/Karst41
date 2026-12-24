"""Optional input adapter for reviewing first-play-01 in Windows Terminal.

Only change the console attached to this launcher. Run the existing
play_local.py in this process, so all of its checks and options apply.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import runpy
import sys


@contextmanager
def vt_keys() -> Iterator[None]:
    if sys.platform != "win32" or not sys.stdin.isatty():
        raise SystemExit("Open Windows Terminal or use scripts/play_local.py directly.")

    import ctypes
    from ctypes import wintypes
    import msvcrt

    # https://learn.microsoft.com/windows/console/setconsolemode
    enable_virtual_terminal_input = 0x0200
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    keyboard = wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdin.fileno()))
    mode = wintypes.DWORD()
    if not kernel.GetConsoleMode(keyboard, ctypes.byref(mode)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.SetConsoleMode(keyboard, mode.value | enable_virtual_terminal_input):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not kernel.SetConsoleMode(keyboard, mode.value):
            raise ctypes.WinError(ctypes.get_last_error())


if __name__ == "__main__":
    with vt_keys():
        launcher = Path(__file__).resolve().parents[2] / "scripts" / "play_local.py"
        runpy.run_path(str(launcher), run_name="__main__")
