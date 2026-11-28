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
"""

from pathlib import Path

from tests.contracts.test_first_job import first_job
from tests.character_helpers import place
from tests.server.test_crews import content, callers, invite  # noqa: F401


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
