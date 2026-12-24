"""#340: one body can't close the Halo corridor, and leavers land off the approach.

The Halo door (90,12) is reachable only from (89,12), at the end of a
three-wide corridor (x 82-89, y 11-13). With the doorstep pair at (85,11)
and (87,13) (#329), one body at (86,12) closed every way in, because
`movement.move()` refuses a diagonal past a body on either side tile
(#316 follow-up 5, 7281780181). The owner approved the creative lead's fix
(#340 7283515533): the pair stand side by side at (86,11) and (87,11), rows
12 and 13 stay a two-wide lane, and leavers land on (88,13), not (89,12).
"""

from collections import deque
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.protocol import Frame
from karst41.server.world.movement import move
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

DIRS = ('up', 'down', 'left', 'right', 'up_left', 'up_right', 'down_left', 'down_right')
DOOR, START, POSTS = (90, 12), (84, 12), ((86, 11), (87, 11))
CORRIDOR = {(x, y) for x in range(82, 90) for y in range(11, 14)}


@pytest.fixture(scope='module')
def content():
    return load_content(Path(__file__).parents[1]/'src/karst41/content')


def row_with_pair(content, *, blocker: tuple[int, int] | None = None):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Runner', 'node_name': '340'})
    create(game, client, card='none')
    place(game, client, 'sodium-row', (78, 12))
    game.step(5)
    world = game.core.world
    zone = world.zones['sodium-row']
    me = world.actors[client.session.player_id]
    pair = sorted((a for a in zone.actors.values() if a.behaviour.get('template') in ('npc-row-halo-doorstep', 'npc-row-roll')),
                  key=lambda a: a.id)
    for other in list(zone.actors.values()):  # The corridor holds only the pair (and the blocker).
        if other is not me and other not in pair and (other.position in CORRIDOR or other.position == DOOR):
            world.enter(other, zone.id, world.free_tile(zone.id, (40, 12), other))
    for actor in pair:
        assert tuple(actor.behaviour['home']) in POSTS
        if actor.position != tuple(actor.behaviour['home']):
            world.enter(actor, zone.id, tuple(actor.behaviour['home']))
    if blocker:
        body = next(a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sodium-regular')
        world.enter(body, zone.id, blocker)
    world.enter(me, zone.id, START)
    return game, client, world, zone, me, pair


def reachable(world, zone, me) -> set[tuple[int, int]]:
    """Every tile the player reaches from START with the game's own move(), diagonals included."""
    seen, todo = {me.position}, deque([me.position])
    while todo:
        tile = todo.popleft()
        for name in DIRS:
            world.enter(me, zone.id, tile)
            me.cooldowns['move'] = me.cooldowns['knockdown'] = 0
            if move(me, zone, name, 10**9) and me.position not in seen:
                seen.add(me.position)
                todo.append(me.position)
    return seen


def test_340_the_pair_stand_side_by_side_against_the_north_wall(content):
    posts = {s.id: [p.tile for p in s.posts] for s in content.zones['sodium-row'].meta.spawners
             if s.npc in ('npc-row-halo-doorstep', 'npc-row-roll')}
    assert sorted(t for tiles in posts.values() for t in tiles) == sorted(POSTS)
    zone = content.zones['sodium-row']
    assert all(zone.tile_at((x, y)) == 'floor' for x, y in CORRIDOR)  # The slice's floor check.


@pytest.mark.parametrize('blocker', [None, (86, 12), (86, 13), (88, 12), (88, 13)])
def test_340_one_body_in_the_lane_no_longer_closes_the_halo(content, blocker):
    game, client, world, zone, me, pair = row_with_pair(content, blocker=blocker)
    assert DOOR in reachable(world, zone, me), blocker


def test_340_leavers_land_on_88_13_not_the_doors_only_approach(content):
    halo = content.zones['sodium-tin-halo'].meta
    out = next(ex for ex in halo.exits if ex.target_zone == 'sodium-row')
    assert tuple(out.target_tile) == (88, 13)
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Leaver', 'node_name': '340'})
    create(game, client, card='none')
    place(game, client, 'sodium-tin-halo', tuple(out.tile))
    game.step(2)
    act(game, client, Frame('key', {'k': 'e', 't': 0}))
    game.step(30)
    avatar = game.core.characters.sim.avatars[client.session.user_id]
    assert (avatar.zone, avatar.actor.position) == ('sodium-row', (88, 13))
