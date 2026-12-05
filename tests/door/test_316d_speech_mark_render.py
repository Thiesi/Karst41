"""#316 batch 3b: how NEARBY draws the speech mark (terminal UI 2.4 item 5).

The presentation renderer puts `"` in `log_speech` in the column left of
the talker's shape (the panel's gutter). The legacy renderer, with no
gutter, puts it after the name, and the name gives up two cells.
"""

from copy import deepcopy
from dataclasses import asdict

import pytest

from karst41.door.cells import CellBuffer, display_width
from karst41.door.palette import Palette
from karst41.door.present import zone as drawing
from karst41.door.present.paint import Paint
from karst41.door.views.zone import nearby_row, render_zone
from karst41.layout import compute
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.presentation.test_334_hint_and_marks import CONTENT

SIZES = [(80, 24), (132, 50)]


def halo_body(size):
    game = HeadlessServer(deepcopy(CONTENT), character_state={})
    caller = game.connect(width=size[0], height=size[1])
    create(game, caller, archetype=1, card='none')
    place(game, caller, 'sodium-tin-halo', (34, 12))
    game.step(3)
    game.commit_commerce()
    body = deepcopy(game.core.characters.sim.views[caller.session.id].previous['body'])
    assert len(body['nearby']) >= 2
    return body


def palette():
    return Palette(asdict(CONTENT.palette), '256')


@pytest.mark.parametrize('size', SIZES, ids=['80x24', '132x50'])
def test_the_presentation_renderer_puts_the_mark_in_the_gutter_left_of_the_shape(size):
    body = halo_body(size)
    layout = compute(*size)
    plain = CellBuffer(*size)
    drawing.render(plain, body, layout, Paint(palette()))
    body['nearby'][0]['speech'] = True
    marked = CellBuffer(*size)
    drawing.render(marked, body, layout, Paint(palette()))
    x = layout.side.x
    rows = [y for y in range(size[1]) if marked.cells[y][x].glyph == '"']
    assert len(rows) == 1
    y = rows[0]
    assert plain.cells[y][x].glyph == ' '  # The gutter was empty.
    assert marked.cells[y][x].style == Paint(palette())('log_speech')
    assert marked.cells[y][x+1] == plain.cells[y][x+1]  # The shape is untouched.
    assert [marked.cells[y][i] for i in range(x+1, layout.side.right)] == [plain.cells[y][i] for i in range(x+1, layout.side.right)]


@pytest.mark.parametrize('size', SIZES, ids=['80x24', '132x50'])
def test_the_legacy_renderer_puts_the_mark_after_the_name(size):
    body = halo_body(size)
    layout = compute(*size)
    entry = body['nearby'][0]
    entry['speech'] = True
    buffer = CellBuffer(*size)
    render_zone(buffer, body, layout, palette())
    text = nearby_row(entry, layout.side.width)
    y = next(y for y in range(size[1])
             if ''.join(c.glyph for c in buffer.cells[y][layout.side.x:layout.side.x+display_width(text)]) == text)
    end = layout.side.x + display_width(text) - 1
    assert buffer.cells[y][end].glyph == '"' and buffer.cells[y][end-1].glyph == ' '
    assert buffer.cells[y][end].style == palette().style('log_speech')


def test_a_long_name_gives_up_two_cells_for_the_mark():
    width = compute(80, 24).side.width
    entry = {'relation': '~', 'name': 'N' * 40}
    plain, marked = nearby_row(entry, width), nearby_row({**entry, 'speech': True}, width)
    assert marked.endswith(' "') and display_width(marked) <= width
    assert display_width(marked[2:-2]) == width - 4
    assert plain == '~ ' + 'N' * 40  # Unmarked rows are unchanged (the draw truncates them).
