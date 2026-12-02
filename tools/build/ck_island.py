"""Creation Kit helpers for the island's exterior cells (1.3), on top of AgentCreationKit's CK session (whose `ck cell`
opens interior cells only). Run from the AgentCreationKit folder, with a CK that ack launched and that has
Sandbox Room.esp loaded as the active file:

    python "<repo>/tools/build/ck_island.py" open X Y        load island cell X,Y in the render window
    python "<repo>/tools/build/ck_island.py" navmesh X Y ... Recast navmesh (with the landscape) for each cell, finalized
    python "<repo>/tools/build/ck_island.py" navmesh-go X Y   the same, opening the cell with X/Y and Go (cell 0,0)

Save afterwards with `python -m ack ck save`, close with `python -m ack ck close`. See README (navmesh).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as W
import sys
import time

from ack import win32
from ack.ck import CreationKit, CKError

WORLD = 'SBRIsland'
u = ctypes.windll.user32
u.SendMessageW.restype = ctypes.c_ssize_t
u.SendMessageW.argtypes = [W.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
CB_FINDSTRINGEXACT, CB_GETCURSEL, CB_SETCURSEL, WM_COMMAND, WM_SETTEXT, BM_CLICK = 0x158, 0x147, 0x14E, 0x111, 0x0C, 0xF5


def cell_name(x: int, y: int) -> str:
    def n(v):
        return f'm{-v}' if v < 0 else f'p{v}'
    return f'SBRIsland{n(x)}{n(y)}'


def use_world(ck: CreationKit) -> None:
    cv = ck.cell_view
    combo = next(c.hwnd for c in win32.child_controls(cv) if c.cls == 'ComboBox')
    buf = ctypes.create_unicode_buffer(WORLD)
    i = u.SendMessageW(combo, CB_FINDSTRINGEXACT, ctypes.c_size_t(-1).value, ctypes.cast(buf, ctypes.c_void_p).value)
    if i < 0:
        raise CKError(f'{WORLD} is not in the Cell View worldspace list')
    if u.SendMessageW(combo, CB_GETCURSEL, 0, None) == i:
        return
    u.SendMessageW(combo, CB_SETCURSEL, i, None)
    # posted: the Cell View fills its cell list before it answers
    u.PostMessageW(cv, WM_COMMAND, (1 << 16) | u.GetDlgCtrlID(combo), combo)
    time.sleep(3)
    ck.wait_idle(300, settle=2)


def open_cell(ck: CreationKit, x: int, y: int, timeout: float = 300) -> None:
    """Load island cell x, y: double-click it in the Cell View's cell list (the X/Y "Go" boxes only move the camera
    when the cell is already loaded, and the render window keeps the old cell as the current one)."""
    use_world(ck)
    ck.open_cell(cell_name(x, y), timeout)


def open_cell_go(ck: CreationKit, x: int, y: int, timeout: float = 300) -> None:
    """Load island cell x, y with the Cell View's X / Y boxes and Go. Recast on cell 0,0 crashed the Creation Kit
    every time once it was opened by double-clicking it in the cell list; opened this way it worked. (Go only
    moves the camera if another cell of the worldspace is already loaded: use it first in a session.)"""
    use_world(ck)
    cv = ck.cell_view
    controls = win32.child_controls(cv)
    r = W.RECT()
    edits = []
    for c in controls:
        if c.cls == 'Edit':
            u.GetWindowRect(c.hwnd, ctypes.byref(r))
            edits.append((r.top, r.left, c.hwnd))
    low = max(e[0] for e in edits)  # the X and Y boxes: side by side on the lowest row of edits
    ex, ey = [h for _, _, h in sorted(e for e in edits if e[0] == low)]
    for h, v in ((ex, x), (ey, y)):
        u.SendMessageW(h, WM_SETTEXT, 0, ctypes.cast(ctypes.create_unicode_buffer(str(v)), ctypes.c_void_p).value)
    go = next(c.hwnd for c in controls if c.cls == 'Button' and win32._text(c.hwnd) == 'Go')
    u.PostMessageW(go, BM_CLICK, 0, 0)
    want = cell_name(x, y)
    end = time.time() + timeout
    time.sleep(2)
    while time.time() < end:
        if win32._text(ck.render).startswith(want + ' '):
            ck.wait_idle(timeout, settle=2)
            return
        time.sleep(1)
    raise CKError(f'{want} did not load')


def deselect(ck: CreationKit) -> None:
    """Clear the render window's selection (its D key), so Recast covers the whole cell."""
    from ack.ck import inputs
    if ck.status().selection in ('', 'Camera'):
        return
    ck.focus()
    me, ck_thread = ctypes.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(ck.main, None)
    u.AttachThreadInput(me, ck_thread, True)
    u.SetFocus(ck.render)
    u.AttachThreadInput(me, ck_thread, False)
    time.sleep(0.3)
    inputs.tap(0x44)  # D
    time.sleep(0.5)
    if ck.status().selection not in ('', 'Camera'):
        raise CKError(f'could not clear the selection ({ck.status().selection})')


def main(argv: list[str]) -> int:
    ck = CreationKit()
    cmd, nums = argv[0], [int(v) for v in argv[1:]]
    cells = list(zip(nums[::2], nums[1::2]))
    for x, y in cells:
        if cmd == 'navmesh-go':
            open_cell_go(ck, x, y)
        else:
            open_cell(ck, x, y)
        print('loaded', cell_name(x, y), flush=True)
        if cmd in ('navmesh', 'navmesh-go'):
            deselect(ck)
            for title, texts in ck.generate_navmesh():
                print(f'  dialog {title!r}: {" | ".join(texts)[:200]}', flush=True)
            print('  navmesh done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
