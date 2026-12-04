"""#371: an actor standing on a fixed walk destination can't hold the probe.

On the runner's s370 set, S11's `probe.walk(caller, (44,3))` in
vatside-clinics timed out after 120 s with an NPC standing on (44,3)
itself. `ProbeService.walk` now moves anyone on a fixed destination aside
with `acceptance_place.clear` (the #338 pattern) and records them in
`moved_aside`. A live goal, which follows a moving actor, is left alone.

The walk runs the script's real `walk` (compiled out of
`accept_s10_netbbs.py`, as in `test_native_navigation.py`) against a real
headless world; a key moves the caller one tile through `World.enter`.
"""

import asyncio
import itertools
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Any

import pytest

from karst41.content.loader import load_content
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.presentation.test_native_navigation import helpers

sys.path.insert(0, str(Path(__file__).parents[2]/'scripts'))
from acceptance_place import clear  # noqa: E402

ZONE, START, GOAL = 'vatside-clinics', (48, 4), (44, 3)
KEYS = {b'\x1b[C': (1, 0), b'\x1b[D': (-1, 0), b'\x1b[B': (0, 1), b'\x1b[A': (0, -1)}


@pytest.fixture
def clinics():
    content = load_content(Path(__file__).parents[2]/'src/karst41/content')
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Walk', 'node_name': '371'})
    create(game, client, card='none')
    place(game, client, ZONE, START)
    game.step(2)
    world = game.core.world
    zone = world.zones[ZONE]
    me = world.actors[client.session.player_id]
    occupant = next(a for a in sorted(zone.actors.values(), key=lambda a: a.id) if a.kind == 'npc')
    clear(world, ZONE, GOAL, keep=(me, occupant))
    world.enter(occupant, ZONE, GOAL)
    assert occupant.position == GOAL and me.position == START
    return game, world, zone, me, occupant


def probe_for(game: Any, world: Any, me: Any) -> tuple[Any, Any, list[str]]:
    async def write(key: bytes) -> None:
        dx, dy = KEYS[key]
        world.enter(me, ZONE, (me.x+dx, me.y+dy))

    async def wait(condition: Any, timeout: float = 10) -> None:
        assert condition()

    async def sleep(delay: float) -> None:
        pass

    clock = itertools.count()  # One second per reading: a held walk reaches its 120 s bound.
    reports: list[str] = []
    probe = helpers(asyncio=NS(sleep=sleep), time=NS(monotonic=lambda: next(clock)),
                    wait=wait, clear=clear)()
    probe.service = NS(world=world, clock=game.core.clock)
    probe.moved_aside, probe.report = [], reports.append
    caller = NS(avatar=NS(actor=me, zone=ZONE), caller=NS(write=write))
    return probe, caller, reports


def test_371_an_actor_on_the_fixed_destination_is_moved_aside_and_recorded(clinics):
    game, world, zone, me, occupant = clinics
    others = {a.id: a.position for a in zone.actors.values() if a is not me and a is not occupant}
    probe, caller, reports = probe_for(game, world, me)
    asyncio.run(probe.walk(caller, GOAL))
    assert me.position == GOAL
    assert probe.moved_aside == [{'zone': ZONE, 'tile': list(GOAL), 'moved': [occupant.id]}]
    assert reports == [f'MOVED ASIDE {ZONE} {GOAL}: {occupant.id}']
    # Moved through World.free_tile to the free tile nearest GOAL + (0,4).
    assert occupant.position != GOAL and zone.passable(occupant.position)
    assert max(abs(occupant.x-GOAL[0]), abs(occupant.y-(GOAL[1]+4))) <= 2
    assert {a.id: a.position for a in zone.actors.values() if a is not me and a is not occupant} == others


def test_371_a_live_goal_never_moves_anyone(clinics):
    game, world, zone, me, occupant = clinics
    probe, caller, reports = probe_for(game, world, me)
    with pytest.raises(AssertionError, match='walk timeout'):
        asyncio.run(probe.walk(caller, lambda: GOAL))
    assert occupant.position == GOAL and probe.moved_aside == [] and reports == []
