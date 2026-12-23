"""Guards for the zone view's refresh, ahead of any stamp optimisation.

`WorldSimulation.publish` skips rebuilding a zone view while its stamp
holds (`world/simulation.py`). Today the stamp changes every tick, because
the combat tick bumps `zone.revision` for every actor in a zone
(`combat/engine.py`, end of the effects loop in `CombatEngine.tick`).

#277 records removing that per-tick bump as a steady-state lever. #308
(closed, not a bug) asked what would then go stale. These tests pin two
caller-visible refreshes with the caller standing still, whatever the
mechanism. Each also has a second refresh path today, and was checked to
pass with the per-tick bump removed:
- the objective hint: the commit changes the focused verb (in the stamp)
  and, for the release, the hatch's state;
- the crew row: `CrewEngine.changed()` bumps every member's zone.
A stamp optimisation that drops those paths as well fails here.

A private cash change and the end of combat can fall between all those
signals. Keep them live even in a quiet pocket without passing traffic.
"""

from pathlib import Path

from karst41.content.loader import ContentTree
from karst41.server.clock import TICK_HZ
from karst41.server.rules.combat import COMBAT_SECONDS
from tests.contracts.test_first_job import first_job
from tests.character_helpers import place
from tests.server.test_crews import content, callers, invite  # noqa: F401
from tests.world.test_on_foot import Reader


def published(game, client) -> dict:
    return game.core.characters.sim.views[client.session.id].previous['body']


def test_view_refresh_objective_recorded_while_standing_still_updates_next_hint(repo_root: Path) -> None:
    """#308: the next published view's hint names the new stage, one tick
    after the objective's commit, with nothing else in the zone changing
    for the caller."""
    game, caller, owner, iid = first_job(repo_root)
    actor = game.core.characters.sim.avatars[caller.session.user_id].actor
    job = owner.state.engine.instances[iid]
    game.step()
    assert 'Next: Release the parcel hatch' in published(game, caller)['hint']
    owner.actions.perform(caller.session, iid, job.stages[1].targets[0])
    game.step(50)
    tile = actor.position
    game.commit_commerce()
    assert owner.state.engine.instances[iid].index == 2
    game.step()
    assert actor.position == tile, 'the caller must stand still'
    assert "Next: Collect Vesper's parcel" in published(game, caller)['hint']


def test_view_refresh_beacon_set_while_standing_still_reaches_next_crew_row(callers) -> None:
    """#308: a beacon on a crew-mate in another zone shows in the next
    published crew row, though nothing in the viewer's zone changes."""
    game, one, two, _ = callers
    invite(game, one, two)
    place(game, two, 'core-plaza', (30, 5))
    game.step(5)
    actor = game.core.characters.sim.avatars[one.session.user_id].actor
    tile = actor.position
    assert not any(m['beacon'] for m in published(game, one)['crew'])
    game.core.crews.perform(one.session, 'beacon', two.session.player_id)
    game.step()
    assert actor.position == tile, 'the caller must stand still'
    row = next(m for m in published(game, one)['crew'] if m['id'] == two.session.player_id)
    assert row['beacon'] and row['zone'] == 'Meridian Plaza'


def test_a_balance_and_the_end_of_combat_during_one_quiet_second(content: ContentTree) -> None:
    """#277. Neither a change in cash nor a clock boundary needs a footstep."""
    visitor = Reader(content, 'sodium-tin-halo', (8, 10))
    game = visitor.game
    for _ in range(8):
        game.step()
        visitor.pump()
    player = visitor.player
    now = game.clock.now_utc().timestamp()
    player.progress["last_exchange"] = now - COMBAT_SECONDS + 6.5 / TICK_HZ
    initial = player.chits_hand
    start = visitor.actor.position
    for step in range(1, TICK_HZ + 1):
        if step == 5:
            # Isolate a change to this character's facts. No vendor,
            # combat or movement command to trigger another refresh.
            player.chits_hand += 1
            visitor.manager.touch(player.id)
        game.step()
        visitor.pump()
        me = visitor.display.body['me']
        assert visitor.actor.position == start
        assert me['chits'] == initial + int(step >= 5)
        assert me['in_combat'] == (step <= 6)
