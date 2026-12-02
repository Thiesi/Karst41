"""#350 4d: the cost of one Lattice core view in the Tin Halo's Back room.

S11 never jacks in, so it can't time the ICE intent strings. This builds the
core body for one runner who walked into the Back room (Tripwire, Turnstile
and Liar all present, the Tripwire firing) 1000 times and prints the cost per
view. Run it against main's src and the PR's src in turn; it prints the tree.

#358: `--crowd HERE ELSEWHERE` instead times the Tripwire's intent line alone
with HERE more runners in the Back room and ELSEWHERE in The Board (copies of
the first runner's presence, for timing only).

Usage (the PYTHONPATH separator is `;` on Windows, `:` elsewhere):
       PYTHONPATH=<tree>/src;<checkout> python scripts/measure_350_4d_view_cost.py [views]
       PYTHONPATH=<tree>/src;<checkout> python scripts/measure_350_4d_view_cost.py --crowd 7 30 [calls]
"""

from __future__ import annotations

import statistics
import sys
import time
from copy import copy
from dataclasses import replace
from pathlib import Path

import karst41
from karst41.content.loader import load_content
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer


def back_room() -> tuple[object, object, object]:
    content = load_content(Path(karst41.__file__).parent/'content')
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
    for room in ('room-1', 'room-3'):
        presence.room_destination, presence.move_until = room, game.clock.now_tick()
        game.step(2)
    game.step(25)  # The Tripwire's warning is over: it's firing.
    assert presence.room == 'room-3'
    return game, caller, presence


def per_view_us(game, caller, presence, views: int, batches: int = 5) -> list[float]:
    lat = game.core.lattice
    results = []
    for _ in range(batches):
        start = time.perf_counter()
        for _ in range(views):
            lat.encounters.view(caller.session, presence, lat.view(caller.session, presence))
        results.append((time.perf_counter()-start)*1e6/views)
    return results


def crowd(game, presence, here: int, elsewhere: int) -> None:
    """Copies of the runner's presence: `here` more in its room, `elsewhere` in
    The Board. They share the runner's player and body; only for timing."""
    presences = game.core.lattice.presences
    for n in range(here+elsewhere):
        other = copy(presence)
        if n >= here:
            other.room = 'room-1'
        presences[f'{presence.player_id}#{n}'] = other


def intent_us(game, presence, calls: int, batches: int = 20) -> list[float]:
    encounters = game.core.lattice.encounters
    ice = next(i for i in encounters.defenders(presence) if i.template.class_ == 'tripwire')
    core, tick = encounters.core(presence).id, game.clock.now_tick()
    results = []
    for _ in range(batches):
        start = time.perf_counter()
        for _ in range(calls):
            encounters.ice_intent(ice, presence, core, tick)
        results.append((time.perf_counter()-start)*1e6/calls)
    return results


def main() -> None:
    if sys.argv[1:2] == ['--crowd']:
        here, elsewhere = int(sys.argv[2]), int(sys.argv[3])
        calls = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
        game, caller, presence = back_room()
        crowd(game, presence, here, elsewhere)
        results = intent_us(game, presence, calls)
        print(f'src {Path(karst41.__file__).parents[2].name}: Tripwire intent, {here} more here and {elsewhere} '
              f'elsewhere, {calls} calls x {len(results)} batches: min {min(results):.2f} us, '
              f'median {statistics.median(results):.2f} us per call')
        return
    views = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    game, caller, presence = back_room()
    results = per_view_us(game, caller, presence, views)
    print(f'src {Path(karst41.__file__).parents[2].name}: Back room core view, {views} views x {len(results)} batches: '
          f'min {min(results):.1f} us, median {statistics.median(results):.1f} us per view')


if __name__ == '__main__':
    main()
