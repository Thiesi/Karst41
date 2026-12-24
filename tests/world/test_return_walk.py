"""Walking home. Arch §5.4 and §5.5.5. The directory cannot see through walls."""
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.place_validation import validate_places
from karst41.server.world import on_foot
from karst41.server.world.city import first_sign
from tests.character_helpers import place
from tests.world.test_on_foot import Reader


HALL, CLINICS = "vatside-wake-hall", "vatside-clinics"
SILL = (20, 14)


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path(__file__).resolve().parents[2] / "src/karst41/content")


def finish(r: Reader) -> list[tuple[int, int]]:
    steps = []
    for _ in range(200):
        if not r.avatar.walking:
            break
        r.advance()
        steps.append(r.actor.position)
    assert not r.avatar.walking and not r.avatar.travel
    return steps


def select(r: Reader, digit: str) -> None:
    r.go("m")
    r.go("w")
    r.go(digit)
    assert r.display.body["cursor"] == int(digit) - 1
    r.go("enter")


def test_only_discovered_stops_are_on_the_return_ticket(ward: ContentTree) -> None:
    r = Reader(ward, HALL, (6, 5))
    r.go("m")
    r.go("w")
    plan = r.display.body["plan"]
    assert plan["points"] == [[6, 6], [13, 6], [8, 10]]
    assert all(not row[21:].strip() for row in plan["block"][12:])
    assert not first_sign(ward, HALL, (HALL, CLINICS), r.manager.sim.ways(HALL, r.session))
    r.go("escape")
    # Arrive from the street with no memory of the passage in between.
    place(r.game, r.client, HALL, (35, 17))
    r.advance()
    position = r.actor.position
    assert SILL not in r.avatar.perception.remembered[HALL]
    assert first_sign(ward, HALL, (HALL, CLINICS), r.manager.sim.ways(HALL, r.session))[:2] == (38, 16)
    select(r, "1")
    assert not set(finish(r)) - {position}
    assert r.actor.position == position
    assert SILL not in r.avatar.perception.remembered[HALL]


@pytest.mark.parametrize("opened", [True, False])
def test_a_remembered_door_does_not_grant_entry(ward: ContentTree, opened: bool) -> None:
    r = Reader(ward, HALL, (6, 5), residents=True)
    for x in (8, 14, 19, 21, 26, 32, 35):
        place(r.game, r.client, HALL, (x, 14))
        r.advance()
    place(r.game, r.client, HALL, (35, 17))
    r.advance()
    zone = r.game.core.world.zones[HALL]
    assert SILL in r.avatar.perception.remembered[HALL] and SILL not in r.actor.visible
    before = on_foot.Walk(HALL, r.actor.position, r.actor.health, "Bed", ((6, 6),), False)
    steps = on_foot.path(zone, r.avatar.perception, before, set())
    assert steps and all(x > 20 for (x, _), _ in steps)
    if not opened:
        # The safety interlock won't shut the last way out. Model a
        # closed threshold to test the guide independently of it.
        zone.objects["corridor-door"].open = False
        zone.geometry_revision += 1
        zone.revision += 1
        assert steps == on_foot.path(zone, r.avatar.perception, before, set())
    select(r, "1")
    movements = finish(r)
    if not opened:
        assert min(x for x, _ in movements) > 20
        assert not zone.objects["corridor-door"].open
        return
    assert SILL in movements
    assert r.display.body["focus"]["label"] == "Gurney rail"
    select(r, "4")
    assert SILL in finish(r)
    assert r.display.body["focus"]["label"] == "Clinic Row"
    select(r, "5")
    finish(r)
    assert r.display.body["focus"]["label"] == "Nurse Bea Okafor"
    select(r, "6")
    finish(r)
    assert r.display.body["jack_focus"]["id"] == "wake-terminal"


@pytest.mark.parametrize("x,number,name", [(12, "2", "Sablier Clinic"), (47, "3", "Sablier Pharmacy")])
def test_from_the_wrong_side_of_a_door(ward: ContentTree, x: int, number: str, name: str) -> None:
    r = Reader(ward, CLINICS, (x - 1, 13), residents=True)
    zone = r.game.core.world.zones[CLINICS]
    door = f"clinic-door-{x}"
    # As in the ward, isolate the walker's behaviour from the
    # obstruction interlock. Restore the door by its usual API.
    zone.objects[door].open = False
    zone.geometry_revision += 1
    zone.revision += 1
    r.advance()
    select(r, number)
    assert all(y > 12 for _, y in finish(r))
    assert not zone.objects[door].open
    assert zone.set_door(door, True)
    r.advance()
    select(r, number)
    assert (x, 12) in finish(r)
    assert r.display.body["focus"]["label"] == name


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_a_glimpse_of_the_pharmacy_does_not_cancel_the_walk(
        ward: ContentTree, size: tuple[int, int]) -> None:
    # On the way from surgery. One thin diagonal of floor and a till
    # are in sight. The path between the door and the till is not.
    r = Reader(ward, CLINICS, (45, 14), size, residents=True)
    assert (49, 9) in r.actor.visible and (47, 11) not in r.actor.visible
    select(r, "3")
    assert (47, 12) in finish(r)
    assert r.display.body["focus"]["label"] == "Sablier Pharmacy"
    assert r.actor.position in ((49, 9), (50, 9), (48, 9), (49, 10), (49, 8))


def test_a_shop_walk_is_a_public_door_and_a_fixed_vendor(ward: ContentTree) -> None:
    clinic = ward.looks[CLINICS]
    ward_look = ward.looks[HALL]
    broken = {**ward.looks, CLINICS: replace(clinic, counters={"Wake Hall": "clinic-pharmacy",
                                                               "Main clinic": "clinic-door-12"}),
              HALL: replace(ward_look, familiar=((6, 6, "Gurney rail", "duplicate"), (21, 11, "Wall", "bad")))}
    warnings = []
    validate_places(replace(ward, looks=broken), lambda *args: warnings.append(args[-1]))
    assert sum("a shop walk" in s for s in warnings) == 2
    assert sum("an unrestricted interior stop" in s for s in warnings) == 2
    assert any("distinguish its destinations" in s for s in warnings)
