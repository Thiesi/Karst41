"""Game 5.6. A hurried resident at the precise spots found on the live walk."""
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.npcs.templates import make_actor
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.presentation.test_plaza import press
from tests.server.test_event_engine import advance, force
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def beside(r: Reader, template: str, position: tuple[int, int]) -> None:
    person = make_actor(r.game.core.world.content.npcs[template], "0:bystander",
                        {"posted": True, "home": position})
    r.game.core.world.enter(person, r.actor.zone, position)
    for _ in range(5):
        r.advance()


def reader(city: ContentTree, at: tuple[int, int] = (46, 3)) -> Reader:
    r = Reader(city, "terraces-blocks", at, errand=True)
    r.player.progress.update(opening={"hints": [], "done": True},
                             hints_seen=["shift-runs", "read-back"])
    beside(r, "npc-resident", (45, 4))
    return r


@pytest.mark.parametrize("at", [(46, 3), (64, 3)])
def test_facing_the_gate_still_needs_e(city: ContentTree, at: tuple[int, int]) -> None:
    r = reader(city, at)
    assert r.display.body["lesson"]["marks"] == [[45, 2, "»"]]
    if at == (46, 3):
        assert r.display.body["focus"]["label"] == "Block resident"
    r.go(".")
    for _ in range(60):
        r.advance()
        if not r.avatar.walking:
            break
    assert r.actor.zone == "terraces-blocks" and not r.avatar.travel
    assert r.display.body["focus"]["label"] == "Meridian Plaza"
    press(r, "e")
    assert r.actor.zone == "core-plaza"
    assert not r.manager.sim.arrivals


def test_the_talker_and_table_are_separately_reachable(city: ContentTree) -> None:
    r = Reader(city, "sodium-tin-halo", (30, 13))
    beside(r, "npc-halo-unmoored-runner", (29, 13))
    assert r.display.body["focus"]["id"] == "0:bystander"
    for key in ("m", "w", "6", "enter"):
        r.go(key)
    assert r.actor.position == (30, 13)
    assert r.display.body["focus"]["label"] == "Ferrymen radio"
    assert "Ferrymen radio" in press(r, "e")
    press(r, "escape")
    r.client.send(Frame("intent", {"name": "walk_near", "args": {"target": "0:bystander"}}))
    r.advance()
    assert r.display.body["focus"]["id"] == "0:bystander"
    assert "Unmoored" in press(r, "e")
    press(r, "escape")
    r.go("down")
    assert r.actor.position == (30, 14)
    assert not r.manager.sim.arrivals


def test_freight_with_a_bystander_after_the_back_road(city: ContentTree) -> None:
    r = reader(city)
    assert force(r.game, "curfew")[0][0]["ok"]
    advance(r.game, 7)
    for _ in range(6):
        r.advance()
    r.go(".")
    assert r.display.body["focus"]["verb"] == "request entry to"
    paper = press(r, "e")
    assert all(t in paper for t in ("Sign as freight", "Curfew lifts in", "min (", "UTC"))
    press(r, "f")
    assert r.actor.zone == "terraces-blocks"
    assert r.display.body["focus"]["verb"] == "show papers for"
    press(r, "e")
    assert r.actor.zone == "core-plaza" and r.player.progress["freight"] == {"introduction": {}}
    place(r.game, r.client, "vatside-clinics", (77, 2))
    for _ in range(5):
        r.advance()
    assert r.display.body["focus"]["verb"] == "check gate to"
    assert "Sign as freight" not in press(r, "e")


def test_arrival_forgotten_on_disconnect(city: ContentTree) -> None:
    r = reader(city)
    r.go(".")
    assert r.manager.sim.arrival(r.session)
    r.game.core.sessions.disconnect(r.session)
    assert not r.manager.sim.arrivals


@pytest.mark.parametrize("x,expected", [(8, 17), (41, 36), (59, 55), (71, 74), (100, 93)])
def test_nearest_printed_entrance_to_the_same_desk(city: ContentTree, x: int, expected: int) -> None:
    r = Reader(city, "terraces-blocks", (x, 28))
    for key in ("m", "w", "4"):
        r.go(key)
    assert r.display.body["plan"]["points"][3] == [expected, 24]
    assert "first block" in r.screen()
    r.go("enter")
    for _ in range(60):
        r.advance()
        if not r.avatar.walking:
            break
    assert r.display.body["focus"]["label"] == "Residence Lobby"
    assert abs(r.actor.x - expected) <= 1
    press(r, "e")
    assert r.actor.zone == "terraces-lobby"


def test_a_shared_sign_cannot_advertise_an_unrelated_door(city: ContentTree) -> None:
    look = city.looks["terraces-blocks"]
    wrong = replace(look, entrances={"Lobby": ((17, 24), (45, 2))})
    assert "distinct public doors" in str(validate(replace(city, looks={**city.looks, look.id: wrong})))
