"""#316 batch 2b item 1: the control-row fit (presentation lead's fit spec,
technical lead 7424953947 and build notes 7490882349; long labels,
presentation lead 7491049454).

- State and reset are separate cells. The reset gives way first, then the
  cost. "Flip <label>" and the state never give way.
- The shape is fixed per control from its widest ordinary form; "waiting
  for safe closure" may drop more.
- A selected control's full values replace the detail's guidance line.
- Every shipped control, at both sizes, in the on, off and pending states.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.door.cells import display_width
from karst41.layout import compute
from karst41.server.interlock import FLIP_COST, Interlock, fit_control
from karst41.server.protocol import Frame
from tests.fake_terminal import FakeTerminal
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.lattice.test_encounters import enter
from tests.lattice.test_engine import intent
from tests.lattice.test_interlock import control_room, flip
from tests.presentation.test_client_foundations import display

ROOT = Path(__file__).resolve().parents[2]
SIZES = ((80, 24), (132, 50))
PENDING = 'waiting for safe closure'
GUIDANCE = 'Select ICE to inspect and target. Select data to start a three-second lift.'


def shipped_controls() -> list[Any]:
    content = load_content(ROOT/'src/karst41/content')
    return [(core.id, control) for core in content.cores.values() for room in core.rooms for control in room.controls]


CONTROLS = shipped_controls()


def row(control: Any, state: str, reset_in: int | None, width: int | None) -> list[str]:
    interlock = SimpleNamespace(control_view=lambda core, c: {'state': state, 'reset_in': reset_in})
    interlock.control_cells = lambda core, c: Interlock.control_cells(interlock, core, c)
    return Interlock.control_row(interlock, 'core', control, width)['cells']


def starts(cells: list[str]) -> list[int]:
    """Each cell's column, with the two-cell gaps."""
    at, out = 0, []
    for cell in cells:
        out.append(at)
        at += display_width(cell) + 2
    return out


def test_there_are_93_shipped_controls_and_every_label_fits_21_cells():
    assert len(CONTROLS) == 93
    assert max(len(control.label) for _, control in CONTROLS) <= 21


@pytest.mark.parametrize('size', SIZES, ids=lambda size: f'{size[0]}x{size[1]}')
def test_every_shipped_control_row_fits_in_every_state(size):
    width = compute(*size).menu_for(False).listing.width
    for core, control in CONTROLS:
        ordinary = [row(control, state, reset_in, width) for state in ('on', 'off')
                    for reset_in in (None, control.reset_seconds, 9, 1)]
        pending = [row(control, PENDING, reset_in, width) for reset_in in (None, control.reset_seconds, 1)]
        for cells in ordinary + pending:
            assert display_width('  '.join(cells)) <= width, (core, control.id, cells)
            assert cells[0] == 'Flip '+control.label, (core, control.id)  # Never gives way, never cut.
            assert cells[1].strip() in ('on', 'off', PENDING)
            if len(cells) == 4:
                assert cells[3] == FLIP_COST
            if len(cells) == 3:
                assert cells[2] == FLIP_COST, (core, control.id, cells)  # The reset gave way first.
        # One shape for the ordinary forms: the same cells at the same columns.
        assert len({len(cells) for cells in ordinary}) == 1, (core, control.id)
        assert len({tuple(starts(cells)) for cells in ordinary}) == 1, (core, control.id)
        # The pending state may drop more, never less.
        assert all(len(cells) <= len(ordinary[0]) for cells in pending), (core, control.id)


def test_the_presentation_leads_numbers_hold_at_the_132x50_split():
    assert compute(132, 50).menu_for(False).listing.width == 52
    assert compute(80, 24).menu_for(False).listing.width == 66
    longest = max((control for _, control in CONTROLS), key=lambda control: len(control.label))
    assert display_width('  '.join(row(longest, PENDING, None, 52))) <= 52


def test_a_wide_list_shows_every_cell_and_a_narrow_one_drops_the_reset_then_the_cost():
    control = SimpleNamespace(id='hall-doors', label='Hall doors', reset_seconds=600)
    assert [c.strip() for c in row(control, 'on', None, 80)] == ['Flip Hall doors', 'on', '600s ordinary reset', FLIP_COST]
    assert [c.strip() for c in row(control, 'on', None, 41)] == ['Flip Hall doors', 'on', FLIP_COST]  # 15+2+3+2+19.
    assert [c.strip() for c in row(control, 'on', None, 24)] == ['Flip Hall doors', 'on']
    assert [c.strip() for c in row(control, PENDING, None, 52)] == ['Flip Hall doors', PENDING]
    assert row(control, 'on', None, None) == ['Flip Hall doors', 'on', '600s ordinary reset', FLIP_COST]
    assert fit_control(['Flip Hall doors', 'off', '42s remaining', FLIP_COST], 600, 80)[1:3] == \
        ['off', '42s remaining      ']  # Padded to "600s ordinary reset", so the cost stays put.


def test_386_the_fit_measures_in_cells_so_a_wide_glyph_label_never_overflows():
    """#386 item 1 (review 7496920245): `fit_control` sizes in display cells,
    as the validator measures labels. Not reachable today (every shipped
    label is ASCII), so this calls the fit directly. Fails on a09c135f: the
    full row counted 59 by len() but drew 60 cells, so it overflowed a 59-cell
    budget by one."""
    label = 'Flip 東 doors'  # 12 characters, 13 cells.
    assert (len(label), display_width(label)) == (12, 13)
    full = fit_control([label, 'on', '600s ordinary reset', FLIP_COST], 600, 80)
    widest = display_width('  '.join(full))
    for budget in range(widest-3, widest+2):
        cells = fit_control([label, 'on', '600s ordinary reset', FLIP_COST], 600, budget)
        assert display_width('  '.join(cells)) <= budget, (budget, cells)
    assert len(fit_control([label, 'on', '600s ordinary reset', FLIP_COST], 600, widest)) == 4
    assert len(fit_control([label, 'on', '600s ordinary reset', FLIP_COST], 600, widest-1)) == 3
    # Padding is in cells too: every cell but the last is as wide as its column.
    assert display_width(full[0]) == 13


@pytest.fixture(params=SIZES, ids=lambda size: f'{size[0]}x{size[1]}')
def runner(request, repo_root: Path):
    content = load_content(repo_root/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    width, height = request.param
    client = game.connect({'user_id': 1, 'handle': 'Wide界1', 'node_name': 'test'}, width=width, height=height)
    create(game, client, archetype=0, name='Runner1', card='none')
    place(game, client, 'core-plaza', (30, 5))
    game.frames_for(client)
    return game, client, request.param, content


def room_menu(game: Any, client: Any) -> dict[str, Any]:
    return next(frame.data['body'] for frame in reversed(game.frames_for(client))
                if frame.type == 'view' and frame.data.get('kind') == 'menu')


def test_the_room_menu_shows_a_fitted_control_row_and_the_selected_controls_full_values(runner):
    game, client, size, content = runner
    presence = enter(game, client, 'lat-civic-ledger')
    control = control_room(game, presence)
    flip(game, client)
    game.commit_commerce()
    intent(game, client, 'lat.cancel')
    client.send(Frame('key', {'k': 'e', 't': 0}))
    game.step(2)
    body = room_menu(game, client)
    width = compute(*size).menu_for(False).listing.width
    index = next(i for i, r in enumerate(body['rows']) if r['id'] == 'control:'+control.id)
    cells = body['rows'][index]['cells']
    assert display_width('  '.join(cells)) <= width and cells[0] == 'Flip '+control.label
    assert cells[1].strip() in ('on', 'off') and cells[-1] in (FLIP_COST, cells[1])
    # Select it: its full values replace the guidance line.
    lattice = game.core.lattice
    lattice.encounters.menus[client.session.id].cursor = index
    client.session.needs_full_view = True
    game.step(2)
    body = room_menu(game, client)
    full = '  '.join(lattice.interlock.control_cells(presence.core, control))
    assert GUIDANCE not in body['detail'] and full.split('  ')[0] in body['detail']
    assert 's remaining' in full and FLIP_COST in full
    # Both renderers draw the row whole and the detail's full values.
    for enabled in (True, False):
        model = display(content, *size, enabled=enabled)
        model.receive(Frame('view', {'rev': 1, 'kind': 'menu', 'body': body}), 1)
        terminal = FakeTerminal(*size)
        terminal.write(model.render(2)[0])
        screen = terminal.screen_text()
        drawn = next(line for line in screen.splitlines() if 'Flip '+control.label in line)
        assert '  '.join(cells).rstrip() in drawn and '...' not in drawn, (enabled, drawn)
        detail = ' '.join(line.strip('║│ ') for line in screen.splitlines())
        assert all(part in detail for part in full.split('  ')[1:]), (enabled, full)
        assert 'Select ICE to inspect' not in screen



def test_the_validator_measures_control_labels_in_cells():
    """Technical lead on the #385 review: the limit is in cells, so a wide
    character counts two. 11 wide characters are 11 characters but 22 cells."""
    from karst41.content.validate import validate
    tree = load_content(ROOT/'src/karst41/content')
    core = tree.cores['lat-relay-mile']

    def relabel(label: str) -> list[str]:
        rooms = tuple(replace(room, controls=tuple(replace(c, label=label) if c.id == 'relay_open' else c
                                                   for c in room.controls)) for room in core.rooms)
        tree.cores[core.id] = replace(core, rooms=rooms)
        return [str(p) for p in validate(tree) if 'over 21 cells' in str(p)]

    assert relabel('界' * 10) == []
    assert any('relay_open' in p for p in relabel('界' * 11))
    assert any('relay_open' in p for p in relabel('R' * 22))
    assert relabel('R' * 21) == []
