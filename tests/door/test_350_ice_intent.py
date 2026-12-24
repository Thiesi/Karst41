"""#350 4d: ICE intent lines and the next trace consequence.

The server builds each ICE's state in the owner-approved words (#316
7311610949 §2), what it fears and its 80x24 short form; `me.trace_next`
carries the next threshold's consequence (owner decision #350 7343032578).
The door lists every ICE in the room, one row each, the target with its
integrity; the alarm state wraps whole onto 2 rows at 80x24; what doesn't
fit is counted. Newcomer check: in the Back room, the newcomer reads that
the wire fires in 2 s, and which key answers it.
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.door.model import Display
from karst41.door.cells import display_width
from karst41.server.lattice.encounters import ICE_TEXT, TRACE_NEXT, TRACE_NEXT_DISTRICT, TRACE_NEXT_OTHER
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
APPROVED_STATES = (r"alarm in \d+\.\d s, then 8 to you", r"firing: hit [23] of 3 in \d+\.\d s",
                   r"done firing, now \+10 trace a second until broken")


@pytest.fixture
def halo():
    return make_halo()


def make_halo():
    """Runner 1 (Noor) jacked in at the Tin Halo's board and inside lat-tin-halo."""
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S350'})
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
    presence.cell = 'lat-sodium-row-c03'
    game.frames_for(caller)
    lat.encounters.enter(caller.session, 'lat-tin-halo', risk=True)
    game.step(3)
    return content, game, caller, lat, presence


def walk_to_back_room(halo) -> None:
    _, game, _, _, presence = halo
    for room in ('room-1', 'room-3'):
        presence.room_destination, presence.move_until = room, game.clock.now_tick()
        game.step(2)
    assert presence.room == 'room-3'


def view(halo) -> dict[str, Any]:
    _, _, caller, lat, presence = halo
    return lat.encounters.view(caller.session, presence, lat.view(caller.session, presence))[1]


def ice_row(body: dict[str, Any], name: str) -> dict[str, Any]:
    return next(row for row in body['room']['ice'] if row['name'] == name)


def screen(info, content, body: dict[str, Any], width: int, height: int) -> str:
    display = Display(replace(info, width=width, height=height, color_depth='256'))
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    frame = Frame('view', {'rev': 1, 'kind': 'lattice', 'body': body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(width, height)
    terminal.write(display.render(1)[0])
    return terminal.screen_text()


def map_rows(text: str, width: int) -> list[str]:
    """The map area's text, left of the side panel, without the frame."""
    side = 24
    return [line[1:width-side-1].rstrip() for line in text.splitlines()[1:]]


# --- server -------------------------------------------------------------------

def test_the_tripwire_speaks_each_approved_state_in_turn(halo):
    _, game, _, lat, presence = halo
    walk_to_back_room(halo)
    seen = []
    for _ in range(80):  # Warning (2 s), three hits a second apart, then the alarm.
        row = ice_row(view(halo), 'Tripwire')
        if row['intent'] and (not seen or seen[-1] != row['intent']):
            seen.append(row['intent'])
        game.step(1)
    states = [next(i for i, pattern in enumerate(APPROVED_STATES) if re.fullmatch(pattern, text)) for text in seen]
    assert states == sorted(states) and set(states) == {0, 1, 2}, seen
    assert any(text == 'alarm in 2.0 s, then 8 to you' for text in seen) or seen[0].startswith('alarm in '), seen
    assert 'firing: hit 2 of 3' in ' '.join(seen) and 'firing: hit 3 of 3' in ' '.join(seen), seen
    row = ice_row(view(halo), 'Tripwire')
    assert (row['fears'], row['short']) == ICE_TEXT['tripwire'] == ('Any attack hurts it. Break it to stop it.', 'wire on the door')


def test_an_untriggered_tripwire_has_no_state_only_its_short_form(halo):
    _, _, _, _, presence = halo
    presence.room = 'room-3'  # Placed, not walked in: no entry, no activation.
    row = ice_row(view(halo), 'Tripwire')
    assert row['intent'] is None and row['short'] == 'wire on the door'


def test_the_turnstile_blocks_forward_travel_but_never_retreat(halo):
    _, _, _, lat, presence = halo
    walk_to_back_room(halo)
    row = ice_row(view(halo), 'Turnstile')
    assert row['intent'] == 'blocks passage. Retreat open'
    assert (row['fears'], row['short']) == ('Break it, or open it with a key.', 'passage gate')
    presence.opened.add(row['id'])
    assert ice_row(view(halo), 'Turnstile')['intent'] == 'gate open'
    presence.opened.clear()
    assert ice_row(view(halo), 'Turnstile')['intent'] == 'blocks passage. Retreat open'
    lat.encounters.find_ice(row['id']).gate_open = True
    assert ice_row(view(halo), 'Turnstile')['intent'] == 'gate open'


def test_the_liar_says_one_thing_is_fake_until_the_map_is_verified(halo):
    _, _, _, lat, presence = halo
    walk_to_back_room(halo)
    row = ice_row(view(halo), 'Liar')
    assert row['intent'] == "one thing in this room isn't real"
    assert (row['fears'], row['short']) == ('Compass shows the real map. Breaking it removes the fake.', 'one thing is fake')
    presence.verified_maps.add(lat.encounters.core(presence).id)
    assert ice_row(view(halo), 'Liar')['intent'] is None


def test_other_ice_carry_no_intent_and_keep_their_counter_label(halo):
    _, game, _, lat, presence = halo
    walk_to_back_room(halo)
    ice = lat.encounters.find_ice(ice_row(view(halo), 'Tripwire')['id'])
    other = deepcopy(ice)
    other.template = replace(ice.template, class_='ticker')
    assert lat.encounters.ice_intent(other, presence, 'lat-tin-halo', game.clock.now_tick()) == \
        {'intent': None, 'fears': None, 'short': None}
    assert ice_row(view(halo), 'Tripwire')['counter'] == ice.template.counter_label  # Content unchanged.


def test_every_trace_line_is_one_row_of_at_most_21_cells():
    lines = [*TRACE_NEXT.values(), *TRACE_NEXT_DISTRICT.values(), *TRACE_NEXT_OTHER.values()]
    assert lines and all(display_width(text) <= 21 for text in lines), lines


@pytest.mark.parametrize('policy, in_core, expected', [
    ('black', True, ('at 50: owner alerted', 'at 100: owner IDs you')),
    ('civic', True, ('at 50: on registry', 'at 100: Wardens come')),
    ('corporate', True, ('at 50: all ICE wake', 'at 100: Hound hunts')),
    ('corporate', False, ('at 50: trace alert', 'at 100: Hound hunts')),
    ('street', True, ('at 50: zone warning', 'at 100: forced out')),
    ('street', False, ('at 50: zone warning', 'at 100: forced out')),
    (None, False, ("at 50: it's logged", "at 100: it's logged")),
])
def test_trace_next_names_the_next_threshold_only(halo, monkeypatch, policy, in_core, expected):
    _, _, _, lat, presence = halo
    encounters = lat.encounters
    monkeypatch.setattr(encounters, 'policy', lambda p: policy)
    if not in_core:
        monkeypatch.setattr(encounters, 'core', lambda p: None)
        monkeypatch.setattr(lat, 'public', lambda p: False)
    scope = encounters.core(presence).id if in_core else lat.sectors.records[presence.sector].id
    presence.trace_seen.pop(scope, None)
    presence.trace = 0
    assert encounters.trace_next(presence) == expected[0]
    presence.trace = 50  # At 50 the first threshold is behind.
    assert encounters.trace_next(presence) == expected[1]
    presence.trace = 30
    presence.trace_seen[scope] = {50}  # Crossed, then decayed: 50 doesn't come again.
    assert encounters.trace_next(presence) == expected[1]
    presence.trace, presence.trace_seen[scope] = 100, {50, 100}
    assert encounters.trace_next(presence) is None  # Nothing past 100.


def test_no_trace_line_where_trace_doesnt_count(halo, monkeypatch):
    _, _, _, lat, presence = halo
    encounters = lat.encounters
    presence.trace = 0
    monkeypatch.setattr(encounters, 'policy', lambda p: 'none')
    assert encounters.trace_next(presence) is None
    monkeypatch.setattr(encounters, 'policy', lambda p: 'street')
    monkeypatch.setattr(encounters, 'core', lambda p: None)
    monkeypatch.setattr(lat, 'public', lambda p: True)
    assert encounters.trace_next(presence) is None


def test_the_view_carries_the_tin_halos_next_consequence(halo):
    body = view(halo)  # The Tin Halo is a black core, owner Vesper.
    assert body['me']['trace_next'] == 'at 50: owner alerted'


# --- door ---------------------------------------------------------------------

@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_every_ice_has_its_own_row_and_the_wire_says_when_it_fires(info, halo, size):
    content, game, _, _, _ = halo
    walk_to_back_room(halo)
    body = view(halo)
    rows = map_rows(screen(info, content, body, *size), size[0])
    text = '\n'.join(rows)
    tripwire = next(r for r in rows if '‼ Tripwire' in r and '║' not in r)  # Beneath the plan, not in the box.
    assert re.search(r'‼ Tripwire  alarm in \d\.\d s, then 8 to you', tripwire), text
    assert any('‼ Turnstile  blocks passage. Retreat open' in r for r in rows), text
    assert any("‼ Liar  one thing in this room isn't real" in r for r in rows), text
    assert any(r.startswith(' In here') or r.startswith('In here') for r in rows), text
    assert 'Tab target  1-7 cast' in screen(info, content, body, *size)  # The keys that answer it.


def test_the_target_row_keeps_its_integrity(info, halo):
    content, _, _, _, presence = halo
    walk_to_back_room(halo)
    body = view(halo)
    target = ice_row(body, 'Tripwire')
    body['me']['target'] = target['id']
    rows = map_rows(screen(info, content, body, 80, 24), 80)
    assert any(re.search(r'> ‼ Tripwire 20/20  alarm in \d\.\d s, then 8 to you', r) for r in rows), rows


def test_at_80x24_the_alarm_state_wraps_whole_onto_two_rows(info, halo):
    content, game, _, _, _ = halo
    walk_to_back_room(halo)
    game.step(60)  # Past three hits: the alarm.
    body = view(halo)
    assert ice_row(body, 'Tripwire')['intent'] == 'done firing, now +10 trace a second until broken'
    rows = [r.strip() for r in map_rows(screen(info, content, body, 80, 24), 80)]
    at = rows.index('‼ Tripwire')
    assert rows[at+1] == 'done firing, now +10 trace a second until broken', rows
    assert any(r.startswith('‼ Turnstile') for r in rows) and any(r.startswith('‼ Liar') for r in rows), rows
    assert any(r.startswith('In here') for r in rows), rows  # 5 of 5 rows.
    rows = [r.strip() for r in map_rows(screen(info, content, body, 132, 50), 132)]
    assert '‼ Tripwire  done firing, now +10 trace a second until broken' in rows, rows  # One row at 132x50.


def test_ice_that_dont_fit_are_counted_not_cut(info, halo):
    content, _, _, _, _ = halo
    walk_to_back_room(halo)
    body = view(halo)
    extra = [{**ice_row(body, 'Liar'), 'id': f'extra-{n}', 'name': f'Echo {n}'} for n in range(3)]
    body['room']['ice'] = [*body['room']['ice'], *extra]
    rows = [r.strip() for r in map_rows(screen(info, content, body, 80, 24), 80)]
    shown = [r for r in rows if r.startswith('‼ ')]
    more = next(r for r in rows if r.endswith(' more') and r.startswith('+'))
    hidden = int(more.split()[0][1:])
    assert len(shown)+hidden == 6+1, rows  # Six ICE and "In here": each shown or counted.


def test_the_current_box_counts_what_it_cannot_show(info, halo):
    content, _, _, _, _ = halo
    walk_to_back_room(halo)
    text = screen(info, content, view(halo), 80, 24)
    box = [line for line in text.splitlines() if '║' in line]
    assert any(re.search(r'\+\d+\s*║', line) for line in box), text


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_the_next_trace_consequence_shows_under_trace(info, halo, size):
    content, _, _, _, _ = halo
    lines = screen(info, content, view(halo), *size).splitlines()
    at = next(i for i, line in enumerate(lines) if '│TRACE ' in line)
    assert 'at 50: owner alerted' in lines[at+1], lines[at:at+2]


def test_the_trace_consequence_is_never_dropped_from_a_full_panel(info, halo):
    content, _, _, _, _ = halo
    body = view(halo)
    body['sweep_warnings'] = [{'cell': 'room-1', 'ticks': 10*n} for n in range(1, 9)]  # Never-dropped rows.
    text = screen(info, content, body, 80, 24)
    assert 'at 50: owner alerted' in text, text


# --- cost ---------------------------------------------------------------------

def test_the_intent_strings_add_little_to_a_core_view(monkeypatch):
    """#350 4d's measurement (S11 never jacks in): building the Back room view
    with the intent strings and trace line costs at most 0.25 ms more per view
    than with them stubbed out, in the same process (min of 5 batches)."""
    from scripts.measure_350_4d_view_cost import back_room, per_view_us
    game, caller, presence = back_room()
    encounters = game.core.lattice.encounters
    built = min(per_view_us(game, caller, presence, 200))
    monkeypatch.setattr(encounters, 'ice_intent', lambda *a: {'intent': None, 'fears': None, 'short': None})
    monkeypatch.setattr(encounters, 'trace_next', lambda presence: None)
    stubbed = min(per_view_us(game, caller, presence, 200))
    assert built-stubbed < 250, (built, stubbed)


def test_at_132x50_every_ice_in_the_back_room_shows_its_counter_line(info, halo):
    # Presentation lead's #357 ruling (canon :621): where rows are free, every
    # ICE gets its counter line, right under its own row.
    content, _, _, _, _ = halo
    walk_to_back_room(halo)
    rows = [r.strip() for r in map_rows(screen(info, content, view(halo), 132, 50), 132)]
    for name, fears in (('Tripwire', 'Any attack hurts it. Break it to stop it.'), ('Turnstile', 'Break it, or open it with a key.'),
                        ('Liar', 'Compass shows the real map. Breaking it removes the fake.')):
        at = next(i for i, r in enumerate(rows) if r.startswith(f'‼ {name}  '))
        assert rows[at+1] == f'{name}: {fears}', rows[at:at+2]


def test_at_80x24_counter_lines_never_push_a_row_off(info, halo):
    content, game, _, _, _ = halo
    walk_to_back_room(halo)
    game.step(60)  # The alarm: 5 of 5 rows, none spare.
    rows = [r.strip() for r in map_rows(screen(info, content, view(halo), 80, 24), 80)]
    assert not any(r.startswith(('Tripwire: ', 'Turnstile: ', 'Liar: ')) for r in rows), rows
    assert any(r.startswith('In here') for r in rows) and not any(r.endswith(' more') for r in rows), rows


def test_a_runner_who_walks_in_mid_volley_is_warned_not_told_it_is_firing(halo):
    # #357 review 7345571266: volleys are per ICE, warnings per runner. A
    # runner still inside their warning reads the alarm form, not "firing".
    _, game, _, lat, presence = halo
    walk_to_back_room(halo)
    game.step(35)  # The first runner's warning is over and the wire has fired.
    ice = lat.encounters.find_ice(ice_row(view(halo), 'Tripwire')['id'])
    assert 0 < ice.shots < 3, ice.shots
    tick = game.clock.now_tick()
    late = replace(ice.activations[presence.player_id], warned=tick+15)  # As if just walked in.
    ice.activations[presence.player_id] = late
    assert lat.encounters.ice_intent(ice, presence, 'lat-tin-halo', tick)['intent'] == 'alarm in 1.5 s, then 8 to you'
    ice.activations[presence.player_id] = replace(late, warned=tick)
    assert lat.encounters.ice_intent(ice, presence, 'lat-tin-halo', tick)['intent'].startswith('firing: hit ')


# --- two runners (the presentation lead's #357 check, TL ruling) ----------------

@pytest.fixture
def crew(halo):
    return add_second_runner(halo)[:4]


def add_second_runner(halo):
    """Runner 1 (Noor) as in `halo`, and runner 2 (Ines) jacked in at the same
    board, in the same core, waiting in The Board next to the Back room."""
    content, game, one, lat, p1 = halo
    two = game.connect({'user_id': 2, 'handle': 'Ines', 'node_name': 'S357'})
    create(game, two, archetype=0, card='none', name='Ines')
    game.core.contracts.game.players[two.session.player_id].progress['wake_combat'] = 'skipped'
    place(game, two, 'sodium-tin-halo', (10, 13))  # Beside the market board (9,14).
    game.step(3)
    act(game, two, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    p2 = lat.presences[two.session.player_id]
    p2.cell = 'lat-sodium-row-c03'
    game.frames_for(two)
    lat.encounters.enter(two.session, 'lat-tin-halo', risk=True)
    game.step(3)
    assert lat.encounters.core(p1) is lat.encounters.core(p2)
    p2.room_destination, p2.move_until = 'room-1', game.clock.now_tick()
    game.step(2)
    return game, lat, p1, p2, two


def watch(game, lat, p1, p2, ticks: int, leave_at: int | None = None) -> list[tuple[str, bool, bool]]:
    """Runner 2's Tripwire line each tick, and whether each runner lost integrity that tick."""
    ice = next(i for i in lat.encounters.defenders(p2) if i.template.class_ == 'tripwire')
    rows = []
    for n in range(ticks):
        if n == leave_at:  # Runner 1 walks back out mid-volley.
            p1.room_destination, p1.move_until = 'room-1', game.clock.now_tick()
        line = lat.encounters.ice_intent(ice, p2, lat.encounters.core(p2).id, game.clock.now_tick())['intent'] or ''
        before = (p1.integrity, p2.integrity)
        game.step(1)
        rows.append((line, p1.integrity < before[0], p2.integrity < before[1]))
    return rows


def told_the_truth(rows: list[tuple[str, bool, bool]]) -> None:
    """A "to you" line is followed by a real hit on runner 2; no hit, no "to you"."""
    hit_two = [i for i, (_, _, two) in enumerate(rows) if two]
    for i, (line, _, _) in enumerate(rows):
        if line.endswith('to you'):
            assert any(h >= i for h in hit_two), (i, line, rows)
    if not hit_two:
        assert not any(line.endswith('to you') for line, _, _ in rows), rows


@pytest.mark.parametrize('gap', [20, 0])
def test_a_second_runner_is_never_promised_a_hit_that_goes_to_the_first(halo, crew, gap):
    game, lat, p1, p2 = crew
    walk_to_back_room(halo)  # Runner 1 arrives; the Tripwire warns, then locks on.
    game.step(gap)
    p2.room_destination, p2.move_until = 'room-3', game.clock.now_tick()
    game.step(2)
    rows = watch(game, lat, p1, p2, 60)
    assert sum(one for _, one, _ in rows) >= 2 and not any(two for _, _, two in rows), rows  # Every hit is runner 1's.
    told_the_truth(rows)
    lines = [line for line, _, _ in rows if line]
    assert lines and not any(line.endswith('to you') for line in lines), lines
    assert any(line.startswith('firing: hit ') for line in lines) or gap == 20, lines
    assert lines[-1] == 'done firing, now +10 trace a second until broken', lines


def test_when_the_first_runner_leaves_the_second_is_warned_and_hit(halo, crew):
    game, lat, p1, p2 = crew
    walk_to_back_room(halo)
    p2.room_destination, p2.move_until = 'room-3', game.clock.now_tick()
    game.step(1)
    assert p2.room == 'room-3'
    rows = watch(game, lat, p1, p2, 60, leave_at=0)  # Runner 1 leaves before any shot.
    assert any(two for _, _, two in rows), rows  # The volley turns to runner 2.
    told_the_truth(rows)
    assert any(line.endswith('to you') for line, _, _ in rows), rows


def test_the_wires_line_builds_each_runner_once_and_only_for_its_room(monkeypatch):
    # #358 (#357 review 7352949702): the line used to build a Runner twice for
    # every runner in the room, per view. Now once each, and none elsewhere.
    from scripts.measure_350_4d_view_cost import back_room, crowd
    game, _, presence = back_room()
    crowd(game, presence, 2, 5)  # 3 runners in the Back room, 5 in The Board.
    encounters = game.core.lattice.encounters
    ice = next(i for i in encounters.defenders(presence) if i.template.class_ == 'tripwire')
    built, real = [], encounters.runner
    monkeypatch.setattr(encounters, 'runner', lambda p: built.append(p.room) or real(p))
    assert encounters.ice_intent(ice, presence, 'lat-tin-halo', game.clock.now_tick())['intent']
    assert built == ['room-3']*3, built


@pytest.mark.parametrize('gap, first', [(0, '2.0'), (8, '1.2')])
def test_a_bystanders_first_hit_counts_down_with_the_targets_alarm(gap, first):
    # #358 (presentation lead's re-check 7354634870, mid357.py timelines): while
    # the volley's target is still warned, the other runner's "firing: hit 1"
    # counts down to that warning's end, as the target's alarm does, never a
    # frozen "in 0.0 s". Runner 1 arrives `gap` ticks before runner 2.
    halo = make_halo()
    game, lat, p1, p2, _ = add_second_runner(halo)
    if gap:
        walk_to_back_room(halo)
        game.step(gap-2)
        movers = (p2,)
    else:
        p1.room_destination, p1.move_until = 'room-1', game.clock.now_tick()
        game.step(2)
        movers = (p1, p2)
    for p in movers:
        p.room_destination, p.move_until = 'room-3', game.clock.now_tick()
    game.step(1)
    ice = next(i for i in lat.encounters.defenders(p2) if i.template.class_ == 'tripwire')
    pairs = []
    while ice.shots == 0:
        tick = game.clock.now_tick()
        pairs.append(tuple(lat.encounters.ice_intent(ice, p, 'lat-tin-halo', tick)['intent'] for p in (p1, p2)))
        game.step(1)
    assert len(pairs) > 5, pairs
    seconds = []
    for lines in pairs:
        alarm = [line for line in lines if line.startswith('alarm in ')]
        firing = [line for line in lines if line.startswith('firing: hit 1 of 3 in ')]
        assert len(alarm) == len(firing) == 1, lines  # One target, one bystander.
        assert alarm[0].split()[2] == firing[0].split()[6], lines
        seconds.append(firing[0].split()[6])
    assert seconds[0] == first and seconds[-1] == '0.1', seconds
    assert seconds == [f'{(len(seconds)-n)/10:.1f}' for n in range(len(seconds))], seconds
