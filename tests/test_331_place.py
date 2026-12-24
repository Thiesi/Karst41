"""#331: staging an actor moves aside anyone already on the tile.

S42 relocates a regular to (11,10) on the Row, beside the caller at (10,10).
A wanderer or resident standing there made `World.enter` refuse the tile
(#329 run 46350187525). The fixture moves the occupant to the free tile
nearest (11,14), then enters the staged actor through `World.enter`.
"""

import sys
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.world.actors import Actor
from karst41.server.world.registry import World
from karst41.server.world.zone import ZoneInstance
from tests.character_helpers import create, place as place_caller
from tests.harness import HeadlessServer

sys.path.insert(0, str(Path(__file__).parents[1]/'scripts'))
from acceptance_place import boarding_spot, clear, place, walk_away_step  # noqa: E402

TILE = (11, 10)
Row = tuple[World, ZoneInstance, list[Actor]]


@pytest.fixture
def row() -> Row:
    content = load_content(Path(__file__).parents[1]/'src/karst41/content')
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Stage', 'node_name': '331'})
    create(game, client, card='none')
    place_caller(game, client, 'sodium-row', (10, 10))
    game.step(2)
    world = game.core.world
    zone = world.zones['sodium-row']
    regulars = sorted((a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sodium-regular'),
                      key=lambda a: a.id)
    return world, zone, regulars


def test_331_an_occupied_tile_is_cleared_then_entered(row):
    world, zone, (staged, occupant, *_) = row
    for other in [a for a in zone.actors.values() if a.position == TILE]:
        world.enter(other, zone.id, world.free_tile(zone.id, (11, 14), other))
    world.enter(occupant, zone.id, TILE)  # A wanderer happens to stand there.
    with pytest.raises(ValueError, match='entry tile is blocked'):
        world.enter(staged, zone.id, TILE)  # The #329 failure, without the fixture.
    assert place(world, zone.id, staged, TILE) == [occupant.id]
    assert staged.position == TILE and occupant.position != TILE
    assert abs(occupant.position[0]-TILE[0]) + abs(occupant.position[1]-TILE[1]) >= 2  # Off the scene.
    assert [a.id for a in zone.actors.values() if a.position == TILE] == [staged.id]


def test_331_a_free_tile_moves_no_one(row):
    world, zone, (staged, *_) = row
    for other in [a for a in zone.actors.values() if a.position == TILE and a is not staged]:
        world.enter(other, zone.id, world.free_tile(zone.id, (11, 14), other))
    before = {a.id: a.position for a in zone.actors.values() if a is not staged}
    assert place(world, zone.id, staged, TILE) == []
    assert staged.position == TILE
    assert {a.id: a.position for a in zone.actors.values() if a is not staged} == before


def test_331_the_staged_actor_already_there_stays(row):
    world, zone, (staged, *_) = row
    place(world, zone.id, staged, TILE)
    assert place(world, zone.id, staged, TILE) == [] and staged.position == TILE


def test_s42_walk_away_keeps_a_second_regular_on_the_street(row: Row) -> None:
    world, zone, (speaker, neighbour, *_) = row
    caller = next(a for a in zone.actors.values() if a.position == (10, 10))
    place(world, zone.id, speaker, TILE)
    clear(world, zone.id, (9, 10))
    clear(world, zone.id, (10, 9))
    assert walk_away_step(zone, caller) == (b'\x1b[D', (9, 10))
    place(world, zone.id, neighbour, (9, 10))
    before = {a.id: a.position for a in zone.actors.values()}
    assert walk_away_step(zone, caller) == (b'\x1b[A', (10, 9))
    assert {a.id: a.position for a in zone.actors.values()} == before


def test_s15_boarding_spot_avoids_a_commuter_beside_the_platform(row: Row) -> None:
    world, street, (visitor, commuter, *_) = row
    owner = next(a for a in street.actors.values() if a.position == (10, 10))
    zone = world.zones['core-tram-hub']
    place(world, zone.id, owner, (39, 14))
    place(world, zone.id, visitor, (39, 13))
    assert boarding_spot(zone, visitor, owner) == (39, 13)
    place(world, zone.id, commuter, (40, 13))
    # The north square is free for this visitor but E would talk.
    before = {a.id: a.position for a in zone.actors.values()}
    assert boarding_spot(zone, visitor, owner) == (38, 14)
    assert {a.id: a.position for a in zone.actors.values()} == before
