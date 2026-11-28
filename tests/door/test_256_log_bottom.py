"""#256 (technical lead and presentation lead, #321): when the stop rule
leaves log rows blank because an older entry doesn't fit whole, the blank
rows go above, so the newest line sits on the bottom row beside the hint
row. A log still filling (every entry shown) keeps filling from the top."""

from dataclasses import asdict
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door import chrome as legacy
from karst41.door.cells import CellBuffer
from karst41.door.fit import blank_above, default_log_rows
from karst41.door.layout import compute
from karst41.door.palette import Palette
from karst41.door.present import chrome
from karst41.door.present.paint import Paint


@pytest.fixture
def palette(repo_root: Path) -> Palette:
    return Palette(asdict(load_content(repo_root/'src/karst41/content').palette))


def line(text: str) -> dict:
    return {'kind': 'system', 'channel': 'system', 'role': 'chan_sys', 'text': text,
            'at': '2026-11-28T12:00:00+00:00', '_arrived': 0}


TALL = line(' '.join(['word'] * 200))  # Never fits whole in three rows.


def rows(buffer: CellBuffer, layout) -> list[str]:
    area = layout.log
    text = [''.join(cell.glyph for cell in buffer.cells[y][area.x:area.right]).strip()
            for y in range(area.y, area.y + area.height)]
    # Drop the renderer's own prefix: a gutter glyph ("+ ") or a channel tag ("[sys] ").
    return [row.split(' ', 1)[1] if ' ' in row else row for row in text]


def test_256_blank_above_only_when_older_entries_were_hidden() -> None:
    assert blank_above(1, 3, older_hidden=True) == 2
    assert blank_above(1, 3, older_hidden=False) == 0     # Still filling: from the top.
    assert blank_above(3, 3, older_hidden=True) == 0      # Full: nothing to pad.


def test_256_row_functions_report_the_padding() -> None:
    pad: list[int] = []
    assert len(default_log_rows([TALL, line('Now.')], 78, 3, pad=pad)) == 1 and pad == [2]
    pad = []
    assert len(default_log_rows([line('One.'), line('Two.')], 78, 3, pad=pad)) == 2 and pad == [0]
    pad = []
    assert len(chrome.visible_rows([TALL, line('Now.')], 78, 3, 1000, pad=pad)) == 1 and pad == [2]
    pad = []
    assert len(chrome.visible_rows([line('One.'), line('Two.')], 78, 3, 1000, pad=pad)) == 2 and pad == [0]


def test_256_presentation_log_puts_the_newest_on_the_bottom_row_after_a_stop(palette: Palette) -> None:
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    chrome.log(buffer, layout, Paint(palette), [TALL, line('Now.')], 1000)
    assert rows(buffer, layout) == ['', '', 'Now.']


def test_256_presentation_log_still_filling_fills_from_the_top(palette: Palette) -> None:
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    chrome.log(buffer, layout, Paint(palette), [line('One.'), line('Two.')], 1000)
    assert rows(buffer, layout) == ['One.', 'Two.', '']


def test_256_legacy_log_puts_the_newest_on_the_bottom_row_after_a_stop(palette: Palette) -> None:
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    legacy.render_frame(buffer, layout, palette, 'HEADER', [TALL, line('Now.')], 'hint')
    assert rows(buffer, layout) == ['', '', 'Now.']


def test_256_legacy_log_still_filling_fills_from_the_top(palette: Palette) -> None:
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    legacy.render_frame(buffer, layout, palette, 'HEADER', [line('One.'), line('Two.')], 'hint')
    assert rows(buffer, layout) == ['One.', 'Two.', '']
