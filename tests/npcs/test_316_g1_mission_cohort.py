"""#316 G1 rulings 2 and 3 (technical lead, 7447619862).

2. Game 5.5's "members of one spawning crew do not hunt one another"
   covers the actors one contract spawns: they stay hostile to callers
   and to other jobs' actors, never to each other.
3. A fleeing mission actor flees only within MISSION_LEASH of its mission
   tile; there it stands and fights instead of crossing the zone.
"""

from dataclasses import replace

from karst41.content.schema import StageTarget
from karst41.server.npcs.templates import MISSION_LEASH
from karst41.server.rules.combat import distance
from tests.contracts.test_engine import template
from tests.contracts.test_scenes import mission
from tests.npcs.test_engine import body, city  # noqa: F401  (fixture)


def test_g1_one_jobs_mission_actors_do_not_hunt_each_other(city) -> None:
    game, caller = city
    owner, iid, (one, two) = mission(city, quantity=2)
    npcs = game.core.npcs
    assert not npcs.hostile(one, two) and not npcs.hostile(two, one)
    assert npcs.hostile(one, body(game, caller))  # Still the caller's fight.


def drone_job(city, tid: str):
    """One clear job of one maintenance drone, under its own template id."""
    game, caller = city
    owner = game.core.contracts
    job = template(tid, story=True)
    stage = replace(job.stages[0], target=StageTarget('npc', zone='vatside-clinics', tile=(24, 3),
                                                      npc='npc-maintenance-drone'), quantity=1)
    job = replace(job, stages=(stage,))
    owner.content.contracts[job.id] = owner.state.engine.templates[job.id] = job
    draft = owner.state.fork()
    instance = draft.engine.accept(draft.engine.story_offer(job.id, caller.session.player_id),
                                   (owner.participant(caller.session.player_id),), owner.now())
    owner.write(draft)
    game.commit_commerce()
    owner.scenes.reconcile()
    return next(a for a in owner.world.actors.values() if a.behaviour.get('mission') == instance.id)


def test_g1_two_jobs_mission_actors_still_hunt_each_other(city) -> None:
    game, caller = city
    first, second = drone_job(city, 'job-one'), drone_job(city, 'job-two')
    assert first.behaviour['mission'] != second.behaviour['mission']
    assert game.core.npcs.hostile(first, second)  # hostile_all, another cohort.


def test_g1_a_fleeing_mission_actor_stays_on_its_leash(city) -> None:
    game, caller = city
    owner, iid, (drone,) = mission(city)
    home = tuple(drone.behaviour['home'])
    me = body(game, caller)
    game.core.world.enter(me, drone.zone, (home[0]+1, home[1]))
    drone.health = 1  # Below the 20 % flee line.
    farthest = 0.0
    for _ in range(400):  # 40 s.
        drone.target = me.id
        game.step()
        game.frames_for(caller)
        farthest = max(farthest, distance(home, drone.position))
    assert drone.behaviour.get('state') == 'flee'
    assert farthest <= MISSION_LEASH, farthest
    assert farthest > 0  # It still flees, within the leash.


def test_g1_a_fleeing_street_actor_keeps_fleeing(city) -> None:
    """The leash is for mission actors only; a spawner's guard flees as before."""
    from tests.npcs.test_engine import spawn
    game, caller = city
    (guard,) = spawn(game, 'npc-maintenance-drone')
    start = guard.position
    me = body(game, caller)
    game.core.world.enter(me, guard.zone, (start[0]+1, start[1]))
    guard.health = 1
    farthest = 0.0
    for _ in range(400):
        guard.target = me.id
        game.step()
        game.frames_for(caller)
        farthest = max(farthest, distance(start, guard.position))
    assert farthest > MISSION_LEASH


def test_g1_a_restored_mission_actor_keeps_its_leash_on_the_mission_tile(city) -> None:
    """Head review 7463475310: a scene restored from its checkpoint woke the body
    with `home` on its saved tile (contracts/scenes.py:84), so the leash moved
    with each sleep and wake. The leash is measured from the mission tile (Game
    5.5) and survives save and restore; `home` stays the wake tile."""
    game, caller = city
    owner, iid, (drone,) = mission(city)
    mission_tile = (24, 3)  # tests.contracts.test_scenes.mission's target tile.
    zone = game.core.world.zones[drone.zone]
    fled = game.core.world.free_tile(drone.zone, (mission_tile[0]+6, mission_tile[1]), drone)
    assert MISSION_LEASH - 3 <= distance(mission_tile, fled) <= MISSION_LEASH
    game.core.world.enter(drone, zone.id, fled)  # It fled this far before the zone slept.
    saved = owner.record()
    owner.world.leave(drone)
    owner.install(saved)
    owner.scenes.reconcile()
    (woken,) = [a for a in owner.world.actors.values() if a.behaviour.get('mission') == iid]
    assert woken.position == fled and tuple(woken.behaviour['home']) == fled  # `home` is unchanged.
    me = body(game, caller)
    game.core.world.enter(me, zone.id, game.core.world.free_tile(zone.id, (fled[0]-1, fled[1]), me))
    woken.health = 1  # Below the 20 % flee line.
    farthest = 0.0
    for _ in range(400):  # 40 s.
        woken.target = me.id
        game.step()
        game.frames_for(caller)
        farthest = max(farthest, distance(mission_tile, woken.position))
    assert farthest <= MISSION_LEASH, farthest
