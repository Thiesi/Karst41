"""#338: acceptance staging that a live Row can't break.

- S44's walk to its stage (10,11) timed out twice while someone held the
  tile (runs 46426887631, 46429821028). `clear` moves anyone else off a
  tile through `World.free_tile` and `World.enter`, the occupant's own
  entry rules, and S44 keeps the stage clear until the caller arrives.
- S39's fixture write was refused, "The city is busy" (run 46429821446),
  because a commit was already pending. `commerce_snapshot` names what was
  pending, and S39 waits for commerce to go idle before writing.
"""

import sys
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from tests.character_helpers import create, place as place_caller
from tests.harness import HeadlessServer

sys.path.insert(0, str(Path(__file__).parents[1]/'scripts'))
from acceptance_place import clear  # noqa: E402
from acceptance_staging import commerce_snapshot  # noqa: E402

STAGE = (10, 11)


@pytest.fixture
def row():
    content = load_content(Path(__file__).parents[1]/'src/karst41/content')
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Stage', 'node_name': '338'})
    create(game, client, card='none')
    place_caller(game, client, 'sodium-row', (6, 12))
    game.step(2)
    world = game.core.world
    zone = world.zones['sodium-row']
    regulars = sorted((a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sodium-regular'),
                      key=lambda a: a.id)
    return game, client, world, zone, regulars


def test_338_clear_moves_whoever_holds_the_stage_and_keeps_the_caller(row):
    game, client, world, zone, (occupant, *_) = row
    me = world.actors[client.session.player_id]
    world.enter(occupant, zone.id, world.free_tile(zone.id, STAGE, occupant))
    if occupant.position != STAGE:  # Someone else stands there already: use them.
        occupant = next(a for a in zone.actors.values() if a.position == STAGE)
    others = {a.id: a.position for a in zone.actors.values() if a is not occupant}
    assert clear(world, zone.id, STAGE, keep=(me,)) == [occupant.id]
    assert occupant.position != STAGE and zone.passable(occupant.position)
    assert max(abs(occupant.x - STAGE[0]), abs(occupant.y - (STAGE[1] + 4))) <= 2  # Nearest (10,15).
    assert {a.id: a.position for a in zone.actors.values() if a is not occupant} == others
    assert clear(world, zone.id, STAGE, keep=(me,)) == []  # Nobody left to move.


def test_338_clear_never_moves_a_kept_actor(row):
    game, client, world, zone, _ = row
    me = world.actors[client.session.player_id]
    clear(world, zone.id, STAGE, keep=(me,))
    world.enter(me, zone.id, STAGE)
    assert clear(world, zone.id, STAGE, keep=(me,)) == [] and me.position == STAGE


def test_338_the_snapshot_names_a_pending_commit_and_the_refused_write(row):
    game, client, world, zone, _ = row
    commerce, owner = game.core.commerce, game.core.contracts
    assert commerce_snapshot(commerce) == {'pending': False, 'waiting': [], 'outbox': []}
    owner.write(owner.state.fork())
    seen = commerce_snapshot(commerce)
    assert seen['pending'] and len(seen['outbox']) == 1
    entry = seen['outbox'][0]
    assert entry['joined'] == ['contracts_state']  # Which source it writes.
    assert entry['writer'].startswith('karst41.server.contracts.transactions.join_state')  # Who wrote it.
    with pytest.raises(ValueError, match='The city is busy'):
        owner.write(owner.state.fork())  # What S39 hit: a second write while one is pending.
    game.commit_commerce()
    assert commerce_snapshot(commerce)['pending'] is False
