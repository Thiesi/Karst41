"""A visit to a counter must still work when its keeper flees."""
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.clock import TICK_HZ
from karst41.server.npcs.templates import PROVOCATION_SECONDS
from tests.character_helpers import create, place
from tests.presentation.test_plaza import press
from tests.world.test_arrival import choose
from tests.world.test_on_foot import Reader

STREET = "terraces-blocks"
POST = (102, 9)


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
@pytest.mark.parametrize("busy", [False, True])
def test_5_6_the_blind_can_go_up_again(city: ContentTree, size: tuple[int, int], busy: bool) -> None:
    r = Reader(city, STREET, (98, 10) if not busy else (107, 11), size, residents=True)
    core = r.game.core
    other = r.game.connect({"user_id": 2, "handle": "Lee界", "node_name": "Window"})
    create(r.game, other, name="Lee界", card="none")
    place(r.game, other, STREET, (102, 10) if busy else (103, 4))
    zone = core.world.zones[STREET]
    ivey = next(a for a in zone.actors.values() if a.behaviour.get("template") == "npc-cast-ivey")
    assert ivey.position == POST and ivey.behaviour["posted"]
    visitor = zone.actors[other.session.player_id]
    core.npcs.provoked(visitor, ivey)
    for _ in range(45):
        r.advance()
    assert ivey.behaviour["state"] == "flee" and ivey.position != POST

    # Come here by name. Don't open the power switch from the pavement.
    choose(r, "2")
    seat = (103, 10) if busy else (102, 10)
    assert r.actor.position == seat
    assert "E inspect Letting office" in r.screen()
    screen = press(r, "e")
    assert "ASK IVEY" in screen
    assert r.session.id not in core.lattice.interlock.menus
    assert not any("ASK IVEY" in row["text"] for row in other.session.log_ring)

    # The same person walks home after the danger has passed. No respawn,
    # no jump across the street, no need to go round the block for a chat.
    r.game.clock.advance((PROVOCATION_SECONDS + 1) * TICK_HZ)
    for _ in range(260):
        last = ivey.position
        r.advance()
        assert max(abs(ivey.x - last[0]), abs(ivey.y - last[1])) <= 1
        if ivey.position == POST:
            break
    assert zone.actors[ivey.id] is ivey and ivey.position == POST
    assert r.actor.position == seat
    assert "Ivey" in press(r, "e")
    assert r.session.id not in core.lattice.interlock.menus


def test_a_passer_by_keeps_the_power_controls(city: ContentTree) -> None:
    r = Reader(city, STREET, (102, 10))
    assert "E inspect Block Super hardware" in r.screen()
    choose(r, "2")
    assert "E inspect Letting office" in r.screen()
    press(r, "down")
    assert "E inspect Block Super hardware" in r.screen()


@pytest.mark.parametrize("change", [{"vendor": "anything"}, {"placard": "A" * 141},
                                     {"placard": "MIND\nTHE GAP"}, {"name": ""}])
def test_a_counter_notice_is_public_short_and_never_a_shop(city: ContentTree, change: dict[str, str]) -> None:
    zone = city.zones[STREET]
    objects = tuple(replace(o, params={**o.params, **change}) if o.id == "letting-office" else o
                    for o in zone.meta.objects)
    tree = replace(city, zones={**city.zones, STREET: replace(zone, meta=replace(zone.meta, objects=objects))})
    assert any("placard" in p.message for p in validate(tree))
