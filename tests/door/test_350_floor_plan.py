"""#350 4c: the Tin Halo core as the bar's floor plan.

The owner approved the room labels and place lines (#316 7311610949). The
technical lead's rulings: the room positions swap so the core mirrors the bar;
a place line is logged as "<label>. <line>" on arrival (and for the entry room
at core entry); a box shows its whole place line where it fits (132x50), else
the current room's contents by glyph and label (80x24); the plan is an authored
opt-in on the core (`floor_plan`), only lat-tin-halo sets it, and a core whose
boxes don't fit falls back to 4a's node view.
"""

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.model import Display
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
ROOMS = {'entry': ('Front door', (0, 1), "The bar's door, down here. Everyone who comes in passes it."),
         'room-1': ('The Board', (0, 0), "The work board from underneath. Tonight's jobs, by price."),
         'room-2': ('Back bar', (1, 1), 'Behind the counter, where the cabinet hums. Her old contracts are kept here.'),
         'room-3': ('Back room', (1, 0), 'What Vesper keeps closest, and the latch on her back room door.')}


@pytest.fixture(scope='module')
def halo():
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S350'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (10, 14))  # The Halo market board: the run starts in the bar.
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[pid]
    presence.cell = 'lat-sodium-row-c03'
    game.frames_for(caller)
    lat.encounters.enter(caller.session, 'lat-tin-halo', risk=True)
    game.step(3)
    logs = [line.get('text') for f in game.frames_for(caller) if f.type == 'log' for line in f.data.get('lines', [])]
    return content, game, caller, lat, presence, logs


def view(halo, room=None):
    content, game, caller, lat, presence, _ = halo
    if room:
        presence.room = room
    return lat.encounters.view(caller.session, presence, lat.view(caller.session, presence))[1]


def draw(info, content, body, width, height):
    display = Display(replace(info, width=width, height=height, color_depth='256'))
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    frame = Frame('view', {'rev': 1, 'kind': 'lattice', 'body': body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(width, height)
    terminal.write(display.render(1)[0])
    return display, terminal


def test_the_core_carries_the_approved_rooms_lines_and_its_opt_in(halo):
    content = halo[0]
    core = content.cores['lat-tin-halo']
    assert core.floor_plan
    assert {r.id: (r.label, r.pos) for r in core.rooms} == {rid: (label, pos) for rid, (label, pos, _) in ROOMS.items()}
    for room in core.rooms:
        assert content.text[room.lore[0]].body.strip() == ROOMS[room.id][2]
    assert [d.id for r in core.rooms if r.id == 'room-2' for d in r.data] == ['halo-contract-archive']


def test_only_the_tin_halo_and_the_civic_ledger_opt_into_the_floor_plan(halo):
    # #316 G1 (technical lead 7426476122): the Ledger's rooms got place lines.
    assert sorted(cid for cid, core in halo[0].cores.items() if core.floor_plan) == ['lat-civic-ledger', 'lat-tin-halo']


def test_the_entry_room_line_follows_core_entry_and_each_arrival_logs_its_line(halo):
    content, game, caller, lat, presence, logs = halo
    assert logs[-2:] == ['You enter Tin Halo. B returns along the entry; J starts escape.',
                         "Front door. The bar's door, down here. Everyone who comes in passes it."]
    game.frames_for(caller)
    presence.room = 'entry'
    presence.room_destination, presence.move_until = 'room-1', game.clock.now_tick()
    game.step(2)
    arrived = [line.get('text') for f in game.frames_for(caller) if f.type == 'log' for line in f.data.get('lines', [])]
    assert "The Board. The work board from underneath. Tonight's jobs, by price." in arrived
    # The Back room holds the Liar: its box title may read "SUSPECT: …", but the
    # arrival line and the caption keep the true name (technical lead, #353).
    presence.room_destination, presence.move_until = 'room-3', game.clock.now_tick()
    game.step(2)
    arrived = [line.get('text') for f in game.frames_for(caller) if f.type == 'log' for line in f.data.get('lines', [])]
    assert 'Back room. What Vesper keeps closest, and the latch on her back room door.' in arrived
    body = lat.encounters.view(caller.session, presence, lat.view(caller.session, presence))[1]
    assert body['label'].startswith('SUSPECT: ')
    assert next(c for c in body['cells'] if c['id'] == 'room-3')['label'] == 'Back room'


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_the_rooms_draw_as_the_bars_plan_with_the_current_room_doubled(info, halo, size):
    body = view(halo, 'room-2')  # The Back bar: no ICE, the contract archive.
    display, terminal = draw(info, halo[0], body, *size)
    screen = terminal.screen_text()
    for label, *_ in ROOMS.values():
        assert label.upper() in screen, (label, screen)
    rows = screen.splitlines()
    top = next(i for i, row in enumerate(rows) if 'THE BOARD' in row)
    assert 'BACK ROOM' in rows[top] and rows[top].index('THE BOARD') < rows[top].index('BACK ROOM')  # Back wall.
    low = next(i for i, row in enumerate(rows) if 'FRONT DOOR' in row)
    assert low > top and 'BACK BAR' in rows[low] and rows[low].index('FRONT DOOR') < rows[low].index('BACK BAR')
    assert '╔' in rows[low] and '┌' in rows[low]  # The current room (Back bar) is the double box.
    assert '■ Contract archive' in screen and 'In here  ■ Contract archive' in screen
    assert '(0' not in screen and '(1' not in screen  # No numbered rooms.


def test_at_132x50_every_box_shows_its_whole_place_line(info, halo):
    body = view(halo, 'room-2')
    _, terminal = draw(info, halo[0], body, 132, 50)
    flat = ' '.join(' '.join(terminal.screen_text().split()).split('│'))
    for _, _, line in ROOMS.values():
        assert all(word in flat for word in line.split()), line


def test_a_plan_whose_boxes_dont_fit_falls_back_to_the_node_view(info, halo):
    body = deepcopy(view(halo, 'room-2'))
    for index, cell in enumerate(body['cells']):  # Spread the rooms over 8 columns: boxes under 12 wide.
        cell['x'] = index*2
    display, terminal = draw(info, halo[0], body, 80, 24)
    screen = terminal.screen_text()
    assert 'BACK BAR' not in screen and '■' in screen  # 4a's nodes and caption, not boxes.
    assert 'Back bar' in screen  # The caption still names where you are.


def test_a_core_without_the_opt_in_keeps_the_node_view(info, halo):
    body = deepcopy(view(halo, 'room-2'))
    body['floor_plan'] = False
    _, terminal = draw(info, halo[0], body, 132, 50)
    assert 'BACK BAR' not in terminal.screen_text()


def test_a_core_without_the_opt_in_never_logs_or_sends_a_place_line(halo):
    # #353 review 7321970216: lat-stairwell-c's room lore is walkthrough prose,
    # not a place line; only an authored floor plan has place lines.
    content, game, caller, lat, presence, _ = halo
    others = [core for core in content.cores.values() if not core.floor_plan]
    assert any(room.lore for core in others for room in core.rooms)  # e.g. lat-stairwell-c.
    for core in others:
        assert all(lat.encounters.place_line(room, core) == '' for room in core.rooms), core.id


def test_at_80x24_other_boxes_show_their_name_only(info, halo):
    body = view(halo, 'room-2')
    _, terminal = draw(info, halo[0], body, 80, 24)
    screen = terminal.screen_text()
    for rid, (_, _, line) in ROOMS.items():
        assert line.split()[2] not in screen or rid == 'room-2', (rid, screen)  # No place prose in the boxes.


def test_in_here_lists_controls_and_data_not_the_ice_shown_above(info, halo):
    body = view(halo, 'room-3')  # The Back room: three ICE, the latch and two data.
    _, terminal = draw(info, halo[0], body, 132, 50)
    row = next(r for r in terminal.screen_text().splitlines() if 'In here' in r)
    assert '◘ back door' in row and "■ Vesper's forecast" in row and '‼' not in row, row
