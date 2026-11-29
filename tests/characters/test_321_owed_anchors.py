"""#321 (owner 2026-11-29): amendment 4 covers every owed anchor. Any anchor
from before the record still owed when the record opens plays first, under
the record, so a newcomer hears it before the hall door opens and the hall
drop can't take it (3.3 was lost on the presentation lead's path)."""

import pytest

from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.characters.test_s48c1b_lessons import armed_and_warned, fight
from tests.harness import HeadlessServer

HALL, BY_OKAFOR = "vatside-wake-hall", (34, 18)
FLOOR_LINE = ((5, 10), (8, 10), (20, 14))  # Through the shape, lease and cards regions to the corridor.


def pre_record_anchors(game: HeadlessServer) -> list[str]:
    opening = game.core.opening
    return [lid for lid, (index, ln) in opening.lines.items() if ln.anchor and index < opening.record_beat]


def test_321_every_anchor_from_before_the_record_is_owed_once_it_opens(game: HeadlessServer) -> None:
    """The rule over owed anchors, not a case for 3.3: none is left to wait
    behind 9.9 for the hall drop."""
    client = game.connect()
    game.step(1)
    opening = game.core.opening
    anchors = pre_record_anchors(game)
    assert {"1.1", "2.1", "3.1", "3.3", "6.2"} <= set(anchors)
    state = dict(opening.states[client.session.id], beat=opening.record_beat)
    assert all(opening.owed(state, lid) for lid in anchors)
    before = dict(state, beat=opening.record_beat - 1)
    assert not any(opening.owed(before, lid) for lid in anchors)        # Only once the record opens.


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_321_a_newcomer_hears_3_3_and_6_2_before_the_door_opens(game: HeadlessServer, size) -> None:
    """The presentation lead's path: 25 s reading, the floor line, the drone,
    the record at Okafor; leave the moment 9.9 opens the door."""
    client = game.connect(width=size[0], height=size[1])
    opening = game.core.opening
    state = opening.states[client.session.id]
    game.step(250)                                                    # Reads the first screen.
    for tile in FLOOR_LINE:
        place(game, client, HALL, game.core.world.free_tile(HALL, tile))
        game.step(5)
    armed_and_warned(game, client)
    fight(game, client)
    assert "3.3" in [q[0] for q in state["queue"]]                    # Owed from before the drone.
    place(game, client, HALL, BY_OKAFOR)
    act(game, client, Frame("key", {"k": "e", "t": 0}))
    game.step(10)
    act(game, client, Frame("intent", {"name": "menu_select", "args": {}}))
    wake = game.core.characters.wakes[client.session.id]
    for _ in range(600):
        if wake.stage == "name" and wake.prompt_id:
            break
        game.step()
    act(game, client, Frame("line", {"id": wake.prompt_id, "text": "Noor"}))
    game.step(1)
    game.commit_characters()
    for _ in range(400):
        game.step()
        if "9.9" in state["spoken"]:
            break
    spoken = state["spoken"]
    assert spoken.index("3.3") < spoken.index("9.9") and "6.2" in spoken
    # The door is open: no anchor from before the record is left for the hall drop.
    anchors = set(pre_record_anchors(game))
    assert not anchors & {q[0] for q in state["queue"]}
    place(game, client, "vatside-clinics", (30, 18))                  # Walks straight out.
    game.step(2)
    # Every queued anchor was heard, except an `adjacent` one another line came
    # before (6.5 after Okafor's own 9.3; #322, technical lead 2026-11-29).
    assert {lid for lid in anchors if lid in state["fired"] and not opening.lines[lid][1].adjacent} <= set(spoken)
