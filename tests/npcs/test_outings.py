"""Game 5.5. Errands have no privilege over callers or closed doors."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import Visit
from karst41.content.validate import validate
from karst41.server.clock import TICK_HZ
from karst41.server.npcs.outings import AT_STOP, GIVE_UP, SEAT, STANDING, weight
from karst41.server.world.actors import Actor
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller


HALO = 'sodium-tin-halo'
BLOCK = 'terraces-blocks'


@pytest.fixture(scope='module')
def city() -> ContentTree:
    return load_content(Path('src/karst41/content'))


def test_5_5_out_and_back_without_a_caller_moving_the_crowd(city: ContentTree) -> None:
    assert SEAT == (60, 180) and STANDING == (120, 300) and AT_STOP == (5, 20)
    assert [weight(k) for k in ('counter', 'doorway', 'table')] == [50, 30, 20]
    c = Caller(city, 80, 24, '16', HALO, presentation=True, start=(34, 13))
    npcs = c.game.core.npcs
    zone = npcs.world.zones[HALO]
    spare = npcs.spawners.reserved(zone)
    visitors = [a for a in zone.actors.values() if a.behaviour.get('outings')]
    assert len(visitors) == 3 and zone.template.meta.moving_budget == 1
    rounds = npcs.outings.rounds
    for a in visitors:
        r = rounds[a.id]
        assert a.position == r.home and r.goal is None
        r.ready = 0  # Three holds expire together.
    returned = set()
    started = set()
    stops = set()
    start = c.game.clock.now_tick()
    for tick in range(start, start + 140 * TICK_HZ):
        for a in visitors:
            walk = rounds[a.id]
            out = walk.goal is not None
            before = a.position
            npcs.act(a, zone, tick, spare)
            assert a.position not in spare
            assert sum(abs(p-q) for p, q in zip(before, a.position)) <= 1
            if walk.goal is not None:
                started.add(a.id)
            if walk.visiting_until and a.id not in stops:
                assert a.position in {s.tile for s in walk.crowd.visits}
                assert 5*TICK_HZ <= walk.visiting_until-tick <= 20*TICK_HZ
                stops.add(a.id)
            if out and walk.goal is None:
                assert walk.home == a.position == a.behaviour['home']
                assert 60*TICK_HZ <= walk.ready-tick <= 180*TICK_HZ
                returned.add(a.id)
        assert sum(rounds[a.id].goal is not None for a in visitors) <= 1
        if len(returned) == 3:
            break
    assert len(returned) == 3 and returned == stops == started


def test_5_5_a_blocked_trip_releases_the_slot_then_goes_home(city: ContentTree) -> None:
    c = Caller(city, 120, 36, '256', HALO, presentation=True, start=(34, 13))
    npcs = c.game.core.npcs
    zone = npcs.world.zones[HALO]
    spare = npcs.spawners.reserved(zone)
    actor = next(a for a in zone.actors.values() if a.name == 'Kestrel crew')
    r = npcs.outings.rounds[actor.id]
    # The next step was free at the start. Another body reaches it first.
    r.approach((19, 8))
    other = Actor('test:late', 'Late', handle='Late')
    npcs.world.enter(other, HALO, (19, 8))
    tick = c.game.clock.now_tick()
    assert GIVE_UP == 5*TICK_HZ
    for t in range(tick, tick+GIVE_UP+1):
        npcs.act(actor, zone, t, spare)
    assert r.goal is None and actor.position == r.home
    npcs.world.leave(other)
    npcs.world.enter(actor, HALO, (19, 8))
    npcs.world.enter(other, HALO, r.home)
    for t in range(tick+GIVE_UP+1, tick+3*GIVE_UP+2):
        npcs.act(actor, zone, t, spare)
    assert r.goal is None and actor.position == (19, 8)
    npcs.world.leave(other)
    for t in range(tick+3*GIVE_UP+2, tick+5*GIVE_UP):
        npcs.act(actor, zone, t, spare)
    assert r.goal is None and actor.position == r.home
    npcs.world.leave(actor)
    npcs.outings.prune(npcs.world.actors)
    assert actor.id not in npcs.outings.rounds


def test_5_5_a_held_sleeve_and_an_unpaid_favour(city: ContentTree) -> None:
    c = Caller(city, 80, 24, '256', BLOCK, presentation=True, start=(49, 5))
    npcs = c.game.core.npcs
    zone = npcs.world.zones[BLOCK]
    hand = next(a for a in zone.actors.values() if a.name == 'Laundry hand')
    person = c.game.core.characters.players[c.client.session.player_id]
    before = person.chits_hand, list(person.inventory), dict(person.standing)
    assert 'yellow thread' in ' '.join(play(c, 'e', 4).split())
    assert c.display.body['portrait'] == 'face-mender'
    trip = npcs.outings.rounds[hand.id]
    trip.ready = 0
    assert 'parcel hatch' in ' '.join(play(c, 's', 4).split())
    # A portrait now sits to the left of the conversation. The last
    # word of the question can be on a new line in its text column.
    answer = play(c, 't', 4)
    assert 'See the three little bars?' in ' '.join(
        ' '.join(row[35:-1].strip() for row in answer.splitlines()).split())
    assert (person.chits_hand, list(person.inventory), dict(person.standing)) == before
    assert person.progress['told']['mender'] == ['stitch']
    play(c, 'escape')
    assert 'Still there' in play(c, 'e', 4)
    assert trip.goal is None and hand.position == trip.home
    play(c, 'b')
    play(c, 'left', 4)
    play(c, 'left', 6)
    assert trip.goal is not None and hand.position != trip.home


def test_5_5_outing_stops_are_bound_to_safe_ground(city: ContentTree) -> None:
    zone = city.zones[HALO]
    crowd = next(sp for sp in zone.meta.spawners if sp.visits)
    bad = replace(crowd, visits=(Visit(crowd.posts[0].tile, 'table'), Visit((7, 10), 'doorway')))
    meta = replace(zone.meta, spawners=(bad,), moving_budget=0)
    broken = replace(city, zones={**city.zones, HALO: replace(zone, meta=meta)})
    lines = [p.message for p in validate(broken)]
    assert any('a moving budget' in s for s in lines)
    assert any('distinct from each other and homes' in s for s in lines)
    assert any('post [7, 10] must be passable and clear' in s for s in lines)
