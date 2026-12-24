"""The effective state of a real terminal, through snapshots, deltas and recovery."""

from copy import deepcopy
from itertools import product
from pathlib import Path

from karst41.door.cells import CellBuffer
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.door.palette import Style
from karst41.door.present.paint import XTERM, lab, light_distance
from karst41.server.protocol import Frame
from tests.ansi_style import Rendition
from tests.fake_terminal import FakeTerminal


def test_changing_only_one_ink_keeps_the_whole_effective_rendition() -> None:
    swatches = [
        Style(12, 4, tier='16'), Style(4, 4, tier='16'), Style(208, 235),
        Style(216, 235), Style(216, 243), Style(216, 243, (1, 7)),
        Style(209, 243, (1, 7)), Style(15, 235, (4,)),
        Style((0, 77, 12), (31, 31, 32), tier='truecolor'),
        Style((0, 77, 12), (55, 80, 52), tier='truecolor'),
        Style((50, 80, 12), (55, 80, 52), tier='truecolor'),
    ]
    for before, after in product(swatches, repeat=2):
        one = Rendition().apply(before.sgr()[2:-1].decode())
        via = one.apply(after.after(before)[2:-1].decode())
        assert via == Rendition().apply(after.sgr()[2:-1].decode())
        assert len(after.after(before)) <= len(after.sgr())


def test_each_lightness_uses_the_same_lab_floor() -> None:
    for ink, rgb in enumerate(XTERM):
        assert lab(ink) == lab(rgb)
        for bg in (233, (4, 47, 21), (251, 140, 180)):
            assert light_distance(rgb, bg) == abs(lab(rgb)[0] - lab(bg)[0])


def test_fast_writes_clear_either_half_of_a_wide_handle_and_keep_combining_marks() -> None:
    screen = CellBuffer(8, 2)
    screen.put(0, 0, '合合合合')
    screen.put(1, 0, 'x')
    screen.put(2, 0, '☻')
    screen.put(6, 0, 'z')
    screen.put(7, 0, '\u0301')
    screen.put(0, 1, ' ' * 8, Style(3, 5))
    screen.put(7, 1, '@')
    term = FakeTerminal(8, 2)
    term.write(screen.full())
    assert term.screen_text() == screen.screen_text()
    assert term.cell(1, 0) == 'x' and term.cell(2, 0) == '☻'
    assert term.cell(6, 0) == 'z\u0301' and term.cell(7, 1) == ' '


def test_nested_patch_is_atomic_even_across_list_inserts_and_a_late_error() -> None:
    info = DoorInfo(Path('unused'), Path('.'), {'handle': 'Dusk界', 'user_id': 1}, 80, 24, '256', 600)
    display = Display(info, 'street', presentation=True)
    data = {'title': 'Here', 'lines': ['hello'], 'extra': [{'x': 2}, {'x': 8}]}
    snapshot = Frame('view', {'rev': 1, 'kind': 'text', 'body': deepcopy(data)})
    display.receive(snapshot, 0)
    first, _ = display.render(0)
    assert first
    display.receive(Frame('view', {**snapshot.data, 'rev': 2}), 0.3)
    second, _ = display.render(0.3)
    assert len(second) < len(first) // 4
    ops = [{'op': 'replace', 'path': '/body/extra/0/x', 'value': 3},
           {'op': 'add', 'path': '/body/extra/0', 'value': {}},
           {'op': 'replace', 'path': '/body/extra/2/x', 'value': 9}]
    old = display.body
    display.receive(Frame('delta', {'base': 2, 'rev': 3, 'ops': ops}), .4)
    assert display.body['extra'] == [{}, {'x': 3}, {'x': 9}]
    assert old == data == snapshot.data['body']
    assert old['lines'] is display.body['lines']
    failed = [{'op': 'remove', 'path': '/body/extra/1'}, {'op': 'remove', 'path': '/body/lines/99'}]
    out = display.receive(Frame('delta', {'base': 3, 'rev': 4, 'ops': failed}), .5)
    assert display.body['extra'] == [{}, {'x': 3}, {'x': 9}]
    assert display.revision == 3 and out[0].data['name'] == 'resync'
    display.receive(Frame('view', {**snapshot.data, 'rev': 4}), .6)
    assert display.force_full
    display.render(.6)
    display.key('ctrl-l', .7)
    assert display.force_full
