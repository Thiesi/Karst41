"""#358: a key pressed in the tick a Lattice room move falls due acts in the
room just arrived in.

Input runs before subsystems, so in that tick the screen already shows the
new room while the server was still in the old one: Tab built its list from
the old room (and the arrival then wiped the target), B cancelled the move
instead of retreating, and arrows were refused as busy. `Encounters.arrive`
now runs first in `input()` for a due move (TL ruling 7354139838); ticks
without input are unchanged. Newcomer check: Tab on arrival targets the ICE,
as the hint row says.
"""

from __future__ import annotations

from typing import Any

import pytest

from karst41.server.protocol import Frame
from tests.door.test_350_ice_intent import add_second_runner, make_halo


def arrive_then_press(halo, key: str | None, offset: int) -> None:
    """Start the move from The Board into the Back room, due `offset` ticks
    after the key is handled (0: the key lands in the arrival tick)."""
    _, game, caller, _, presence = halo
    presence.room_destination, presence.move_until = 'room-1', game.clock.now_tick()
    game.step(2)
    assert presence.room == 'room-1'
    if offset < 0:  # Arrive first; press -offset ticks later.
        presence.room_destination, presence.move_until = 'room-3', game.clock.now_tick()
        game.step(-offset)
        assert presence.room == 'room-3' and not presence.room_destination
    else:
        presence.room_destination, presence.move_until = 'room-3', game.clock.now_tick()+offset
    if key:
        caller.send(Frame('key', {'k': key, 't': 0}))
    game.step(1)  # The key is handled first in this tick.


def tripwire(lat, presence):
    return next(i for i in lat.encounters.defenders(presence) if i.template.class_ == 'tripwire')


@pytest.mark.parametrize('offset', [0, -1, -3])
def test_tab_in_the_arrival_tick_targets_the_back_rooms_first_ice(offset):
    halo = make_halo()
    _, _, _, lat, presence = halo
    arrive_then_press(halo, 'tab', offset)
    assert presence.room == 'room-3'
    assert presence.target == lat.encounters.defenders(presence)[0].id, presence.target


def outcome(halo) -> tuple[Any, ...]:
    _, _, _, _, presence = halo
    return presence.room, presence.room_destination, presence.target


@pytest.mark.parametrize('key, expected', [
    ('b', ('room-3', 'room-1')),     # B retreats one room towards the exit, as one tick later.
    ('left', ('room-3', 'room-1')),  # The Board is left of the Back room.
])
def test_b_and_arrows_in_the_arrival_tick_act_as_one_tick_later(key, expected):
    now, later = make_halo(), make_halo()
    arrive_then_press(now, key, 0)
    arrive_then_press(later, key, -1)
    assert outcome(now)[:2] == expected, outcome(now)
    assert outcome(now) == outcome(later)


def test_a_key_before_the_move_is_due_still_cancels_it():
    # Unchanged: one tick early, the screen still shows the move, and B stops it.
    halo = make_halo()
    _, _, _, _, presence = halo
    arrive_then_press(halo, 'b', 2)
    assert (presence.room, presence.room_destination) == ('room-1', None)


def test_no_key_in_the_arrival_tick_arrives_as_before():
    halo = make_halo()
    _, game, caller, lat, presence = halo
    game.frames_for(caller)
    arrive_then_press(halo, None, 0)
    logs = [line.get('text', '') for f in game.frames_for(caller) if f.type == 'log' for line in f.data.get('lines', [])]
    assert presence.room == 'room-3' and not presence.room_destination and presence.target == ''
    assert any(text.startswith('Back room.') for text in logs), logs
    assert presence.player_id in tripwire(lat, presence).activations


# --- two runners in one tick (TL ruling 7354139838) ------------------------------

def snapshot(game, lat, p1, p2) -> tuple[Any, ...]:
    ices = sorted(lat.encounters.core(p1).ice.values(), key=lambda i: i.id)
    return (game.clock.now_tick(),
            tuple((p.room, p.room_destination, p.integrity, round(p.trace, 6)) for p in (p1, p2)), p2.target,
            tuple((i.id, i.integrity, i.shots, i.target, i.next_attack, i.phase,
                   tuple(sorted((pid, repr(a)) for pid, a in i.activations.items()))) for i in ices))


def two_arrive(key: str | None) -> tuple[list[tuple[Any, ...]], list[str], list[str], str]:
    """Both runners' moves into the Back room fall due in the same tick; runner
    1 presses `key` in it (arriving by input), runner 2 arrives by tick."""
    halo = make_halo()
    game, lat, p1, p2, two = add_second_runner(halo)
    one = halo[2]
    p1.room_destination, p1.move_until = 'room-1', game.clock.now_tick()
    game.step(2)
    game.frames_for(one), game.frames_for(two)
    for p in (p1, p2):
        p.room_destination, p.move_until = 'room-3', game.clock.now_tick()
    if key:
        one.send(Frame('key', {'k': key, 't': 0}))
    rows = []
    for _ in range(60):
        game.step(1)
        rows.append(snapshot(game, lat, p1, p2))
    logs = [[line.get('text', '') for f in game.frames_for(c) if f.type == 'log' for line in f.data.get('lines', [])]
            for c in (one, two)]
    return rows, logs[0], logs[1], p1.target


def test_one_runner_arriving_by_input_changes_nothing_but_their_own_key():
    quiet, logs1, logs2, _ = two_arrive(None)
    pressed, pressed1, pressed2, target = two_arrive('tab')
    assert quiet == pressed  # Rooms, integrity, trace, ICE activations, warnings and shots, tick by tick.
    assert (logs1, logs2) == (pressed1, pressed2)
    hits = [n for n, (a, b) in enumerate(zip(quiet, quiet[1:])) if any(y[2] < x[2] for x, y in zip(a[1], b[1]))]
    assert len(hits) >= 2, 'the volley ran inside the window'
    assert target  # Runner 1's own Tab took in the Back room.
