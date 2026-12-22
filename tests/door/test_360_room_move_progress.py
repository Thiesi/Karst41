"""#360: a room or link move shows its progress.

The owner approved the presentation lead's look (record 7361766491, proposal
7357920749) for room moves and district moves alike: the view carries
`me.move_ticks` for room moves too, plus `me.move_to` and `me.move_total`;
caption row 1 reads "<here>  <arrow> <destination>  0.8 s   Esc cancels"
("Esc cancels" moves to row 2 when the row doesn't fit); the caption's arrow
travels along the drawn link, the cells behind it in ui_highlight; and NOW
reads "LINK n.ns". Display only: never "0.0 s", and at 80x24 LINK gives way
through the panel's fit levels without pushing a danger row off.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.door.cells import CellBuffer
from karst41.door.model import Display
from karst41.door.views.lattice import caption, move_caption, render_lattice
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
SIZES = [(80, 24), (132, 50)]
ARROW_GLYPHS = {'↑': '│', '↓': '│', '←': '─', '→': '─'}


def make_runner(core: str | None = 'lat-tin-halo', sector: str = 'lat-sodium-row', cell: str = 'lat-sodium-row-c03'):
    """Noor, jacked in from the Tin Halo's board, at `cell`, inside `core` unless None."""
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S360'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[pid]
    presence.sector, presence.cell = sector, cell
    game.frames_for(caller)
    if core:
        lat.encounters.enter(caller.session, core, risk=True)
    game.step(3)
    return content, game, caller, lat, presence


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def view(runner) -> dict[str, Any]:
    _, _, caller, lat, presence = runner
    return lat.encounters.view(caller.session, presence, lat.view(caller.session, presence))[1]


def display_for(info, content, width, height, presentation):
    display = Display(replace(info, width=width, height=height, color_depth='256'), presentation=presentation)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    return display


def screen(display, body, rev, width, height, *, terminal: FakeTerminal | None = None) -> str:
    frame = Frame('view', {'rev': rev, 'kind': 'lattice', 'body': body})
    encode(frame)
    display.receive(frame, rev)
    # The display can emit terminal diffs across complete protocol views.
    if terminal is None:
        terminal = FakeTerminal(width, height)
    terminal.write(display.render(rev)[0])
    return terminal.screen_text()


def frames_of_a_move(runner, start: str, to: str) -> list[dict[str, Any]]:
    """Every view body from the move's first tick to the arrival, inclusive."""
    _, game, _, lat, presence = runner
    presence.room = start
    lat.encounters.move(presence, to)
    bodies = [view(runner)]
    while bodies[-1]['me']['move_ticks']:
        game.step(1)
        bodies.append(view(runner))
    return bodies


# --- view data ----------------------------------------------------------------

def test_a_room_move_carries_its_countdown_destination_and_length():
    runner = make_runner()
    _, game, _, lat, presence = runner
    idle = view(runner)['me']
    assert (idle['move_ticks'], idle['move_to'], idle['move_total']) == (0, None, 0)
    bodies = frames_of_a_move(runner, 'entry', 'room-1')
    total = bodies[0]['me']['move_total']
    assert total > 1 and bodies[0]['me']['move_ticks'] == total
    assert [b['me']['move_ticks'] for b in bodies] == list(range(total, -1, -1))
    assert all(b['me']['move_to'] == 'room-1' and b['me']['move_total'] == total for b in bodies[:-1])
    assert presence.room == 'room-1'
    assert (bodies[-1]['me']['move_to'], bodies[-1]['me']['move_total']) == (None, 0)


def test_a_district_move_carries_the_same_fields_and_a_link_out_of_the_district_has_no_destination():
    runner = make_runner(core=None)
    _, game, caller, lat, presence = runner
    lat.move(caller.session, 'lat-sodium-row', 'lat-sodium-row-c11')
    me = view(runner)['me']
    assert me['move_to'] == 'lat-sodium-row-c11' and me['move_ticks'] == me['move_total'] > 0
    game.step(2)
    assert view(runner)['me']['move_ticks'] == me['move_total']-2
    # A link into another district: its cell isn't in this view, so no caption
    # or arrow, but LINK still counts down.
    presence.destination = ('lat-terraces', 'lat-terraces-c01')
    me = view(runner)['me']
    assert me['move_to'] is None and me['move_ticks'] > 0


# --- caption and arrow --------------------------------------------------------

@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'presentation'])
@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
def test_the_caption_counts_the_move_down_and_never_shows_zero(info, content, size, presentation):
    runner = make_runner()
    bodies = frames_of_a_move(runner, 'entry', 'room-1')
    display = display_for(info, content, *size, presentation)
    terminal = FakeTerminal(*size)
    for rev, body in enumerate(bodies, start=1):
        text = screen(display, body, rev, *size, terminal=terminal)
        assert '0.0 s' not in text and 'LINK 0.0s' not in text
        ticks = body['me']['move_ticks']
        if ticks:
            assert f'Front door  ↑ The Board  {ticks/10:.1f} s   Esc cancels' in text
            assert f'LINK {ticks/10:.1f}s' in text
        else:
            assert caption(body['cells'], body['edges'], 'room-1', size[0])[0].split('  ')[0] == 'The Board'
            assert 'Esc cancels' not in text and 'LINK' not in text


def test_esc_cancels_moves_to_row_two_when_the_row_does_not_fit():
    body = {'me': {'cell': 'a', 'move_ticks': 8, 'move_to': 'b', 'move_total': 9},
            'cells': [{'id': 'a', 'x': 0, 'y': 0, 'label': 'Housing wiring'},
                      {'id': 'b', 'x': 1, 'y': 0, 'label': 'Service label'}]}
    whole = 'Housing wiring  → Service label  0.8 s   Esc cancels'
    assert move_caption(body, len(whole)) == [whole]
    assert move_caption(body, len(whole)-1) == ['Housing wiring  → Service label  0.8 s', 'Esc cancels']
    for ticks, to in ((0, 'b'), (8, None), (8, 'elsewhere'), (8, 'a')):
        assert move_caption({**body, 'me': {**body['me'], 'move_ticks': ticks, 'move_to': to}}, 80) is None


def arrow_path(buffer: CellBuffer, layout) -> tuple[list[tuple[int, int]], int]:
    """The drawn link the arrow is on (in the field, above the caption),
    ordered toward the arrow's heading, and the arrow's index."""
    area = layout.viewport
    rows = buffer.screen_text().splitlines()
    top = next(y for y in range(area.y, area.y+area.height) if 'Esc cancels' in rows[y])
    found = [(x, y) for y in range(area.y, top) for x in range(area.x, area.x+area.width)
             if buffer.cells[y][x].glyph in ARROW_GLYPHS]
    assert len(found) == 1, found
    (x, y), = found
    arrow = buffer.cells[y][x].glyph
    dx, dy = {'↑': (0, -1), '↓': (0, 1), '←': (-1, 0), '→': (1, 0)}[arrow]
    line = {arrow, ARROW_GLYPHS[arrow]}
    back, ahead = [], []
    px, py = x-dx, y-dy
    while buffer.cells[py][px].glyph in line:
        back.insert(0, (px, py))
        px, py = px-dx, py-dy
    px, py = x+dx, y+dy
    while buffer.cells[py][px].glyph in line:
        ahead.append((px, py))
        px, py = px+dx, py+dy
    return back+[(x, y)]+ahead, len(back)


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('start,to', [('entry', 'room-1'), ('room-1', 'room-3'), ('room-3', 'room-1')])
def test_the_arrow_travels_the_plans_link_with_the_cells_behind_it_lit(info, content, size, start, to):
    runner = make_runner()
    if start == 'room-3':
        frames_of_a_move(runner, 'entry', 'room-1')
        frames_of_a_move(runner, 'room-1', 'room-3')
    bodies = frames_of_a_move(runner, start, to)[:-1]
    display = display_for(info, content, *size, False)
    screen(display, bodies[0], 1, *size)
    layout, palette = display.layout, display.palette
    lit, muted = palette.style('ui_highlight'), palette.style('muted')
    heads = []
    for body in bodies:
        buffer = CellBuffer(layout.width, layout.height, palette.style())
        render_lattice(buffer, body, layout, palette)
        path, head = arrow_path(buffer, layout)
        done = 1-body['me']['move_ticks']/body['me']['move_total']
        assert head == min(len(path)-1, int(done*len(path)))
        assert all(buffer.cells[y][x].style == lit for x, y in path[:head+1])
        assert all(buffer.cells[y][x].style == muted for x, y in path[head+1:])
        heads.append(head)
    assert heads == sorted(heads) and heads[-1] > heads[0]


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
def test_the_arrow_travels_a_node_view_cores_line(info, content, size):
    runner = make_runner(core='lat-stairwell-c', sector='lat-terraces', cell='lat-terraces-c11')
    bodies = frames_of_a_move(runner, 'release', 'wiring')
    display = display_for(info, content, *size, False)
    text = screen(display, bodies[0], 1, *size)
    assert 'Parcel latch  → Housing wiring  0.9 s   Esc cancels' in text
    layout, palette = display.layout, display.palette
    heads = []
    for body in bodies[:-1]:
        buffer = CellBuffer(layout.width, layout.height, palette.style())
        render_lattice(buffer, body, layout, palette)
        path, head = arrow_path(buffer, layout)
        assert buffer.cells[path[head][1]][path[head][0]].style == palette.style('ui_highlight')
        heads.append(head)
    assert heads == sorted(heads) and heads[-1] > heads[0]


@pytest.mark.parametrize("presentation", [False, True], ids=["legacy", "presentation"])
def test_a_link_out_of_the_district_shows_link_but_no_caption_or_arrow(info, content, presentation):
    runner = make_runner(core=None)
    _, game, caller, lat, presence = runner
    presence.destination = ('lat-terraces', 'lat-terraces-c01')
    presence.move_started, presence.move_until = game.clock.now_tick(), game.clock.now_tick()+9
    body = view(runner)
    display = display_for(info, content, 80, 24, presentation)
    text = screen(display, body, 1, 80, 24)
    assert 'LINK 0.9s' in text
    # The footer now advertises the working cancel key even on an
    # uplink. No caption, destination or arrow for a district off-screen.
    assert 'Esc cancels' in text.splitlines()[-2]
    assert text.count('Esc cancels') == 1 and 'public link' not in text
    assert body['me']['move_to'] is None and move_caption(body, 80) is None
    field = text.splitlines()[1:15]
    assert not any(glyph in row[:56] for row in field for glyph in ARROW_GLYPHS)
    act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
    game.step(10)
    assert presence.destination is None and presence.sector == 'lat-sodium-row'


@pytest.mark.parametrize('keymap', ['arrows', 'vi'])
def test_esc_cancels_a_district_move_as_the_caption_says(keymap):
    runner = make_runner(core=None)
    _, game, caller, lat, presence = runner
    caller.session.keymap_id = keymap
    lat.move(caller.session, 'lat-sodium-row', 'lat-sodium-row-c11')
    assert view(runner)['me']['move_to'] == 'lat-sodium-row-c11'
    act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
    game.step(1)
    assert presence.destination is None and presence.cell == 'lat-sodium-row-c03'
    assert view(runner)['me']['move_ticks'] == 0


@pytest.mark.parametrize('keymap', ['arrows', 'vi'])
def test_esc_cancels_a_core_room_move_as_the_caption_says(keymap):
    runner = make_runner()
    _, game, caller, lat, presence = runner
    caller.session.keymap_id = keymap
    presence.room = 'entry'
    lat.encounters.move(presence, 'room-1')
    me = view(runner)['me']
    assert me['move_to'] == 'room-1'
    act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
    game.step(1)
    assert presence.room_destination is None and presence.room == 'entry'
    game.step(me['move_total']+2)  # Past the arrival the move would have had.
    assert presence.room == 'entry' and view(runner)['me']['move_ticks'] == 0


# --- the crowded panel --------------------------------------------------------

@pytest.mark.parametrize('crowd', [False, True], ids=['target-cast-shield', 'and-peers-decoy-event'])
@pytest.mark.parametrize('presentation', [False, True])
def test_at_80x24_link_gives_way_in_a_crowded_panel_and_no_danger_row_leaves(info, content, crowd, presentation):
    """The TL's case: TARGET, a cast, a shield and LINK at once in the Back
    room (Tripwire, Turnstile, Liar). A cast can't start a move in play, so
    this is the panel's worst case, not a reachable one. The crowded variant
    adds four runners, a decoy and an event plan, down to the last resort."""
    runner = make_runner()
    frames_of_a_move(runner, 'entry', 'room-1')
    frames_of_a_move(runner, 'room-1', 'room-3')
    body = view(runner)
    body['me'].update(cast={'name': 'Umbrella', 'ticks': 12},
                      shield={'name': 'Umbrella', 'budget': 20, 'pin_once': False, 'black_meat_once': False})
    body['runner_target'] = {'id': 'p2', 'name': 'Tam', 'integrity_percent': 80, 'burn_allowed': True}
    if crowd:
        body['me']['decoy'] = 3
        body['presences'] = [{'id': f'r{i}', 'cell': 'room-3', 'name': f'Runner {i}', 'role': 'faction_freelance',
                              'relation': 'neutral', 'marker_role': 'player_neutral'} for i in range(4)]
        body['event'] = {'plans': [{'summary': 'Sweep due', 'warning': True}, {'summary': 'Relay hold'}]}
    still = {**body, 'me': {**body['me'], 'move_ticks': 0, 'move_to': None, 'move_total': 0}}
    moving = {**body, 'me': {**body['me'], 'move_ticks': 7, 'move_to': 'room-1', 'move_total': 9}}
    display = display_for(info, content, 80, 24, presentation)
    side = slice(display.layout.side.x, display.layout.side.x+display.layout.side.width)
    terminal = FakeTerminal(80, 24)
    before = [row[side].rstrip() for row in screen(display, still, 1, 80, 24, terminal=terminal).splitlines()]
    after = [row[side].rstrip() for row in screen(display, moving, 2, 80, 24, terminal=terminal).splitlines()]
    assert any(row.startswith('LINK 0.7s') for row in after)
    danger = ('> Tam 80%', 'Umbrella 1.2s', 'at 50:', 'BODY ', 'INTEG', 'TRACE', *(('Sweep due',) if crowd else ()))
    for prefix in danger:
        assert any(row.startswith(prefix) or (' '+prefix) in row for row in before), prefix
        assert any(row.startswith(prefix) or (' '+prefix) in row for row in after), prefix
