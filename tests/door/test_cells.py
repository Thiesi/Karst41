"""Terminal UI §6: independent replay checks destructive terminal behavior."""

import unicodedata

import pytest

from karst41.door.cells import Cell, CellBuffer, cell_width, display_width, truncate
from karst41.door.palette import Style
from tests.fake_terminal import FakeTerminal


def test_cached_copy_preserves_wide_combining_and_rejects_partial_glyphs() -> None:
    source = CellBuffer(80,24)
    source.put(2,2,'界e\u0301')
    target = CellBuffer(80,24)
    target.copy_from(source,0,0,80,24)
    terminal = FakeTerminal()
    terminal.write(target.full())
    assert terminal.cell(2,2) == '界' and terminal.cell(3,2) == ''
    assert terminal.cell(4,2) == 'e\u0301'
    cropped = CellBuffer(80,24)
    cropped.copy_from(source,3,2,1,1)
    cropped.copy_from(source,2,3,1,1)
    cropped.copy_from(source,2,2,1,1)
    screen = FakeTerminal()
    screen.write(cropped.full())
    assert screen.cell(2,2) == screen.cell(3,2) == ' '
    assert source.cells[2][2].glyph == '界'  # Cropping never edits the source.


def test_cached_copy_isolates_rows_clears_old_wide_glyphs_and_keeps_last_cell_safe() -> None:
    source,target = CellBuffer(80,24),CellBuffer(80,24)
    source.put(3,2,'a')
    target.put(2,2,'界')
    target.copy_from(source,3,2,1,1)
    target.put(3,2,'b')
    assert source.cells[2][3].glyph == 'a'
    source.put(78,23,'x')
    source.put(79,23,'y')
    target.copy_from(source,-1,-1,100,30)
    screen = FakeTerminal()
    screen.write(target.full())
    assert screen.cell(2,2) == ' ' and screen.cell(3,2) == 'a'
    assert screen.cell(78,23) == 'x' and screen.cell(79,23) == ' '


def test_wide_glyph_two_cells_and_combining_zero_width() -> None:
    buffer = CellBuffer(80, 24)
    buffer.put(0, 0, "界e\u0301")
    terminal = FakeTerminal()
    terminal.write(buffer.full())
    assert terminal.cell(0, 0) == "界" and terminal.cell(1, 0) == ""
    assert terminal.cell(2, 0) == "e\u0301"
    assert display_width("界e\u0301") == 3


def test_wide_refused_at_last_column_and_never_writes_last_cell() -> None:
    buffer = CellBuffer(80, 24)
    buffer.put(79, 0, "界")
    buffer.put(79, 23, "x")
    buffer.put(78, 23, "界")
    terminal = FakeTerminal()
    terminal.write(buffer.full())
    assert terminal.cell(79, 0) == " "
    assert terminal.cell(79, 23) == " "


def test_clip_by_display_width() -> None:
    assert truncate("界界abc", 6) == "界..."
    assert display_width(truncate("界界abc", 6)) <= 6
    buffer = CellBuffer(80, 24)
    buffer.put(77, 0, "界abc")
    assert buffer.cells[0][77].glyph == "界"
    assert buffer.cells[0][79].glyph == "a"


def test_diff_minimal_moves_and_wide_replacement() -> None:
    before = CellBuffer(80, 24)
    after = CellBuffer(80, 24)
    after.put(1, 1, "abc")
    data = after.diff(before)
    assert data.count(b"H") == 1
    terminal = FakeTerminal()
    terminal.write(before.full())
    terminal.write(data)
    assert terminal.screen_text() == after.screen_text()
    wide = CellBuffer(80, 24)
    wide.put(1, 1, "界")
    terminal.write(wide.diff(after))
    replacement = CellBuffer(80, 24)
    replacement.put(1, 1, "x")
    terminal.write(replacement.diff(wide))
    assert terminal.screen_text() == replacement.screen_text()


def test_unchanged_span_can_end_inside_a_wide_glyph() -> None:
    original = CellBuffer(80, 24)
    original.put(15, 0, '界a')
    original.put(46, 23, 'e\u0301界')
    for column in (14, 15, 16, 17, 47, 48, 77):
        changed = CellBuffer(80, 24)
        changed.copy_from(original, 0, 0, 80, 24)
        for y in (0, 23):
            changed.put(column, y, '界')
        terminal = FakeTerminal()
        terminal.write(original.full())
        terminal.write(changed.diff(original))
        assert terminal.screen_text() == changed.screen_text()


def test_untrusted_controls_never_reach_terminal() -> None:
    buffer = CellBuffer(80, 24)
    buffer.put(1, 1, "A\x1b[31mB\x07\x1b]0;bad\x07C\x1b[2JD")
    terminal = FakeTerminal()
    terminal.write(buffer.full())
    assert "ABCD" in terminal.screen_text()
    assert b"\x07" not in terminal.written


@pytest.mark.parametrize('tier', ('256', 'truecolor'))
@pytest.mark.parametrize('full', (False, True))
def test_6_large_colour_batches_replay_the_same_cells_and_last_pen(tier: str, full: bool) -> None:
    plain, grouped = FakeTerminal(), FakeTerminal()
    before = CellBuffer(80, 24)
    after = CellBuffer(80, 24)
    colours = [(25, 30, 55), (40, 90, 60), (215, 73, 97), (183, 199, 222)]
    if tier == '256':
        pens = [Style(80+i, 17+i//2, (7,) if i == 2 else (), tier) for i in range(4)]
    else:
        pens = [Style(value, colours[i//2], (7,) if i == 2 else (), tier)
                for i, value in enumerate(colours)]
    for y in range(24):
        before.put(1, y, '界'*38, pens[1])
        for x in range(80):
            after.put(x, y, '▀ ▄█'[x % 4], pens[(x+y) % 4])
        after.put(3*y, y, '界e\u0301', pens[y % 4])
    if not full:
        plain.write(before.full())
        grouped.write(before.full())
    original = after.diff(None if full else before)
    after.group_ink = True
    shorter = after.diff(None if full else before)
    assert len(shorter) < len(original)
    plain.write(original)
    # Force cuts through control sequences and multi-byte glyphs.
    for i in range(0, len(shorter), 17):
        grouped.write(shorter[i:i+17])
    assert grouped.screen_text() == after.screen_text() == plain.screen_text()
    assert grouped.renditions == plain.renditions
    assert (grouped.x, grouped.y, grouped.rendition) == (plain.x, plain.y, plain.rendition)
    assert grouped.cell(79, 23) == ' ' and not grouped.pending


def test_6_small_edits_keep_their_minimal_cursor_path() -> None:
    before, after = CellBuffer(80, 24), CellBuffer(80, 24)
    after.put(11, 1, 'Kestrel', Style(214, 17))
    original = after.diff(before)
    after.group_ink = True
    assert after.diff(before) == original
    assert not after.diff(after)


def test_6_a_series_of_blocks_matches_individual_writes_across_wide_edges() -> None:
    marks = ''.join(chr(code) for code in range(0x2500, 0x25a0))
    marks += ''.join(chr(code) for code in range(0x2190, 0x219a)) + '☺♦π§·»√'
    assert all(unicodedata.east_asian_width(ch) not in ('W', 'F')
               and unicodedata.category(ch) not in ('Mn', 'Me')
               and not unicodedata.combining(ch) and cell_width(ch) == 1 for ch in marks)
    assert display_width(marks) == len(marks)
    for left, text in [(-3, marks), (3, '╚'+'═'*9+'╝'), (15, ' ┌───┐ '), (47, '▓'*50)]:
        batch, single = CellBuffer(80, 24), CellBuffer(80, 24)
        for y in (0, 23):
            for buf in (batch, single):
                buf.put(0, y, '界'*40)
            batch.put(left, y, text)
            for x, ch in enumerate(text, left):
                single.put(x, y, ch)
        assert batch.cells == single.cells


def test_6_an_overlay_can_only_replace_a_block_with_a_block() -> None:
    paper = CellBuffer(80, 24)
    paper.put(0, 23, '界A ▀█▄')
    for x in range(-1, 81):
        paper.overlay(x, 23, Cell('▀', Style(105, 53)))
    for forbidden in ('界', '\n', 'k', '▀▀', '', 'A\u0301'):
        paper.overlay(3, 23, Cell(forbidden))
    assert paper.screen_text().splitlines()[-1] == '界A'+'▀'*76+' '
    assert all(c.style == Style(105, 53) for c in paper.cells[-1][3:79])
    term = FakeTerminal()
    term.write(paper.full())
    assert term.screen_text() == paper.screen_text()


def test_6_unchanged_continuation_does_not_split_a_changed_run() -> None:
    before, after = CellBuffer(80, 24), CellBuffer(80, 24)
    before.put(11, 12, '界abc')
    after.put(11, 12, '漢e\u0301nd')
    assert before.cells[12][12] == after.cells[12][12]
    data = after.diff(before)
    assert data.count(b'H') == 1
    assert '漢e\u0301nd'.encode() in data
    term = FakeTerminal()
    term.write(before.full())
    term.write(data)
    assert term.screen_text() == after.screen_text()


def test_6_reused_ink_codes_keep_each_frame_self_contained() -> None:
    before = CellBuffer(80, 24, group_ink=True)
    red, blue = Style(196, 16, (1,)), Style(196, 21, (1,))
    before.put(0, 0, 'old', red)
    before.put(3, 0, ' sign', blue)
    before.full()
    inks = before._transitions.copy()
    assert inks[red, blue] == blue.after(red)
    after = CellBuffer(80, 24, group_ink=True)
    after.put(0, 0, 'new', red)
    after.put(3, 0, ' paint', blue)
    after.put(0, 4, 'ink', Style(214, 21))
    warm = after.diff(before)
    assert before._transitions == inks
    assert warm.startswith(b'\x1b[1;1H' + red.sgr())
    before._transitions.clear()
    assert after.diff(before) == warm
    assert after.full() == after.diff(CellBuffer(81, 24, group_ink=True))


def test_6_repeated_colour_changes_have_a_fixed_space_limit() -> None:
    from karst41.door.cells import MAX_TRANSITIONS

    scene = CellBuffer(132, 50, group_ink=True)
    for i in range(MAX_TRANSITIONS + 12):
        scene.put(i % 132, i // 132, '▀', Style((0, i // 256, i % 256), 0, tier='truecolor'))
    assert scene.full()
    assert len(scene._transitions) <= MAX_TRANSITIONS


def test_6_two_background_changes_can_keep_the_same_ink() -> None:
    from karst41.door.cells import _by_ink

    # Seven fully distinct pens. The repeated foregrounds arrive in
    # the wrong order. The last span is still the caller's final pen.
    pens = [Style(fg, bg) for fg, bg in (
        (76, 222), (120, 222), (153, 99), (76, 99), (15, 20), (153, 20), (208, 12))]
    data = bytes(_by_ink([(p, i, 1, bytes([65+i])) for i, p in enumerate(pens)]))
    assert data.count(b"\x1b[0;") == 2  # Start and the reserved tail.
    assert data.count(b"\x1b[48;5;") == 2
    expected = CellBuffer(80, 24)
    for i, style in enumerate(pens):
        expected.put(i, 1, chr(65+i), style)
    plain, moved = FakeTerminal(), FakeTerminal()
    plain.write(expected.diff(CellBuffer(80, 24)))
    moved.write(data)
    assert moved.screen_text() == plain.screen_text()
    assert moved.renditions == plain.renditions
    assert (moved.x, moved.y, moved.rendition) == (plain.x, plain.y, plain.rendition)
