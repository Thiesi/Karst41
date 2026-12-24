"""#316 batch item 2 (technical lead 7416902997, from 7392172947 (1)).

Stepping onto an `unavailable_target` door logs its existing line once per
approach. The approach resets when the player leaves the door's cell and its
neighbours: the tiles within one step, diagonals included, which is the reach
`ZoneSimulation.interaction_target` already calls adjacent. No new text.
"""

from __future__ import annotations

from tests.server.test_316_step5_hook_lines import SHARED, SHUTTER, logged, press, street
from tests.character_helpers import place

DOOR = (96, 2)  # The Old Works shutter, sodium-row.


def said(caller, since: int) -> list[str]:
    """Only the boundary lines: the street's own voices may speak meanwhile."""
    return [text for text in logged(caller, since) if text in (SHUTTER, SHARED)]


def walk(game, caller, *keys: str) -> None:
    for key in keys:
        press(game, caller, key, 10)


def test_stepping_onto_the_shutter_logs_its_line_once():
    game, caller, _ = street()
    place(game, caller, 'sodium-row', (96, 3))
    since = len(caller.session.log_ring)
    walk(game, caller, 'up')
    assert game.core.world.actors[caller.session.player_id].position == DOOR
    assert said(caller, since) == [SHUTTER]


def test_stepping_off_and_back_on_within_reach_stays_silent():
    game, caller, _ = street()
    place(game, caller, 'sodium-row', (96, 3))
    walk(game, caller, 'up')
    since = len(caller.session.log_ring)
    walk(game, caller, 'down', 'up', 'right', 'left')  # (96,3), the door, (97,2), the door.
    assert game.core.world.actors[caller.session.player_id].position == DOOR
    assert said(caller, since) == []


def test_leaving_its_reach_starts_a_new_approach():
    game, caller, _ = street()
    place(game, caller, 'sodium-row', (96, 3))
    walk(game, caller, 'up', 'down', 'down')  # On it, then (96,4): two steps away.
    since = len(caller.session.log_ring)
    walk(game, caller, 'up', 'up')
    assert game.core.world.actors[caller.session.player_id].position == DOOR
    assert said(caller, since) == [SHUTTER]


def test_e_on_the_shutter_still_answers_after_the_step():
    game, caller, _ = street()
    place(game, caller, 'sodium-row', (96, 3))
    walk(game, caller, 'up')
    since = len(caller.session.log_ring)
    press(game, caller, 'e')
    assert said(caller, since) == [SHUTTER]


def test_a_boundary_without_its_own_words_logs_the_shared_line_on_the_step():
    game, caller, _ = street()
    # Central's three shutters have individual notices. Block Street
    # still has a construction boundary with only the common warning.
    zone = game.core.world.zones['terraces-blocks']
    door = next(obj for obj in zone.objects.values() if obj.spec.params.get('unavailable_target')
                and 'unavailable_text' not in obj.spec.params and zone.passable(obj.spec.tile))
    x, y = door.spec.tile
    start, key = next(((x+dx, y+dy), key) for (dx, dy), key in (((0, 1), 'up'), ((0, -1), 'down'),
                      ((1, 0), 'left'), ((-1, 0), 'right')) if zone.passable((x+dx, y+dy)))
    place(game, caller, zone.id, start)
    since = len(caller.session.log_ring)
    walk(game, caller, key)
    assert game.core.world.actors[caller.session.player_id].position == door.spec.tile
    assert said(caller, since) == [SHARED]
