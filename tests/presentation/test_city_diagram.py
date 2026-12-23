"""What makes it onto a personal map, and what G can do about it."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.content.place_validation import validate_places
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.protocol import Frame
from karst41.server.world.city import Bookmark, connections, first_sign, itinerary, overview, stops
from tests.fake_terminal import FakeTerminal
from tests.world.test_on_foot import Reader

ROOT = Path(__file__).parents[2]
CITY = load_content(ROOT / "src/karst41/content")
WAKE = "vatside-wake-hall"
CLINIC = "vatside-clinics"
PLAZA = "core-plaza"
HALO = "sodium-tin-halo"
ROW = "sodium-row"
BLOCK = "terraces-blocks"
HUB = "core-tram-hub"


def test_personal_map_discloses_only_stops_you_know() -> None:
    for zone in CITY.zones:
        page = overview(CITY, zone, set(), 0, 80)
        assert [r["id"] for r in page["rows"]] == [zone]
        assert list(page["chart"]["at"]) == [zone]
        assert page["chart"]["route"] == [zone] and not page["chart"]["links"]
        assert not page["chart"]["sign"] and "g" not in [a["key"] for a in page["actions"]]
        for other in set(CITY.zones) - {zone}:
            assert other not in repr(page)
            # Sodium Row is also the name of the Halo's district.
            district = CITY.zones[zone].meta.district
            detail = page["detail"].replace("DISTRICT: " + district, "")
            assert CITY.zones[other].meta.name not in detail
    assert "Unvisited (5 doors)" in overview(CITY, BLOCK, {BLOCK}, 0, 80)["detail"]


def test_two_way_lines_only_and_no_unvisited_shortcuts() -> None:
    known = stops(CITY, HALO, {ROW, PLAZA, CLINIC, WAKE, HUB, BLOCK})
    links = connections(CITY, known)
    assert itinerary(links, HALO, WAKE) == (HALO, ROW, PLAZA, CLINIC, WAKE)
    assert itinerary(links, CLINIC, BLOCK) == (CLINIC, PLAZA, BLOCK)
    assert itinerary(links, BLOCK, HUB) == (BLOCK, HUB)
    assert itinerary(connections(CITY, [HALO, PLAZA]), HALO, PLAZA) == ()
    zone = CITY.zones[ROW]
    for changed in ({"hidden": True}, {"requirement": "permit"}, {"relay": "gate-nine"}):
        exits = tuple(replace(e, **changed) if e.target_zone == PLAZA else e for e in zone.meta.exits)
        tree = replace(CITY, zones={**CITY.zones, ROW: replace(zone, meta=replace(zone.meta, exits=exits))})
        shortened = connections(tree, known)
        assert itinerary(shortened, HALO, WAKE) == itinerary(shortened, WAKE, HALO) == ()
    assert first_sign(CITY, HALO, (HALO, PLAZA)) is None
    assert first_sign(CITY, WAKE, (WAKE, CLINIC)) is None
    assert first_sign(CITY, HALO, (HALO, ROW, PLAZA))[2] == "Sodium Row"


@pytest.mark.parametrize("tile", CITY.looks[BLOCK].entrances["Lobby"])
def test_a_city_walk_keeps_the_nearest_signed_door(tile: tuple[int, int]) -> None:
    lobby = "terraces-lobby"
    x, y = tile
    r = Reader(CITY, BLOCK, (x, y + 1))
    r.avatar.seen_zones.update((BLOCK, lobby))
    r.go("m")
    r.go("up")
    assert r.display.body["chart"]["route"] == [BLOCK, lobby]
    assert r.display.body["chart"]["sign"] == "Lobby"
    r.go("g")
    stop = r.manager.sim.arrival(r.session)
    assert stop and stop.goals == (tile,)
    assert r.actor.zone == BLOCK
    r.go("e")
    assert r.actor.zone == lobby


def test_a_door_must_carry_the_real_notice_and_still_be_public() -> None:
    look = CITY.looks[BLOCK]
    zone = CITY.zones[BLOCK]
    original = next(row for row in look.ways if row[2] == "Lobby")
    tile = look.entrances["Lobby"][-1]
    near = (*tile, *original[2:])
    path = (BLOCK, "terraces-lobby")
    assert first_sign(CITY, BLOCK, path, (near,)) == near
    assert first_sign(CITY, BLOCK, path, ((*near[:3], "A private note."),)) is None
    for fields in ({"hidden": True}, {"requirement": "permit"}, {"relay": "gate-nine"}):
        exits = tuple(replace(e, **fields) if e.tile == tile else e for e in zone.meta.exits)
        tree = replace(CITY, zones={**CITY.zones, BLOCK: replace(zone, meta=replace(zone.meta, exits=exits))})
        assert first_sign(tree, BLOCK, path, (near,)) is None


def test_invalid_stops_fail_before_publishing_a_drawing() -> None:
    base = CITY.looks[WAKE]
    problems: list[str] = []
    bad = replace(base, map_cell=CITY.looks[ROW].map_cell, map_note="Bad\x1b[0m")
    validate_places(replace(CITY, looks={**CITY.looks, WAKE: bad}), lambda *args: problems.append(args[-1]))
    assert any("city map stop" in p for p in problems)
    assert any("map note" in p for p in problems)


@pytest.mark.parametrize("tier", ["16", "256", "truecolor"])
@pytest.mark.parametrize("size", [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_complete_diagram_and_first_visit(size: tuple[int, int], tier: str) -> None:
    paint = Paint(Palette({}, tier))
    paint.pictures = Pictures(tier, CITY.pictures)
    device, layout = FakeTerminal(*size), compute(*size)
    previous = None
    known = stops(CITY, HALO, set(CITY.zones))
    for visits, zone, cursor in [(set(), WAKE, 0), (set(known), HALO, known.index(BLOCK)),
                                  (set(known), BLOCK, known.index(HUB))]:
        sheet = overview(CITY, zone, visits, cursor, size[0])
        buf = CellBuffer(*size)
        render(buf, layout, paint, "menu", sheet, [], sheet["hint"], 0, handle="界人")
        device.write(buf.diff(previous))
        text = buf.screen_text()
        assert device.screen_text() == text
        for stop in visits | {zone}:
            assert CITY.zones[stop].meta.name in text
        assert "@ " + CITY.zones[zone].meta.name in text and "Esc/B" in text
        if not visits:
            assert "1 place visited" in text and "Clinic Row" not in text
        else:
            assert "G  Walk to " + sheet["chart"]["sign"] in text
            assert "10 places visited" in text and "═" in text
        previous = buf


def test_chosen_destination_survives_a_crossing_and_does_not_walk_by_itself() -> None:
    r = Reader(CITY, HALO, (8, 11))
    r.avatar.seen_zones.update((ROW, HALO, PLAZA))
    r.go("m")
    for _ in range(len(r.display.body["rows"])):
        if r.display.body["rows"][r.display.body["cursor"]]["id"] == PLAZA:
            break
        r.go("down")
    assert r.display.body["chart"]["route"] == [HALO, ROW, PLAZA]
    r.go("g")
    assert not r.avatar.travel and r.actor.zone == HALO
    for _ in range(50):
        if not r.avatar.walking:
            break
        r.advance()
    assert r.display.body["focus"]["label"] == "Sodium Row"
    r.go("e")
    assert r.actor.zone == ROW and not r.avatar.walking
    start = r.actor.position
    for _ in range(10):
        r.advance()
    assert r.actor.position == start
    r.go("m")
    assert r.display.body["chart"]["route"] == [ROW, PLAZA]
    r.go("g")
    assert r.avatar.walking and r.avatar.walking.title == "Meridian Plaza"
    r.go("escape")
    assert not r.avatar.walking
    r.game.core.sessions.disconnect(r.session)
    assert r.session.id not in r.manager.sim.bookmarks


def first_crossing(size: tuple[int, int], *, errand: bool = False) -> Reader:
    r = Reader(CITY, HALO, (8, 11), size, errand=errand)
    r.avatar.seen_zones.update((ROW, HALO, PLAZA, CLINIC, WAKE))
    r.go("m")
    for _ in range(len(r.display.body["rows"])):
        if r.display.body["rows"][r.display.body["cursor"]]["id"] == WAKE:
            break
        r.go("down")
    assert r.display.body["chart"]["route"] == [HALO, ROW, PLAZA, CLINIC, WAKE]
    assert "[.] if your route shows, else M G" in r.screen()
    r.go("g")
    assert r.actor.zone == HALO and not r.avatar.travel
    assert r.display.body["focus"]["label"] == "Sodium Row"
    r.go("e")
    assert r.actor.zone == ROW and not r.avatar.walking
    return r


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_turns_home_stop_at_each_street(size: tuple[int, int]) -> None:
    r = first_crossing(size)
    for zone, toward, name in [(ROW, PLAZA, "Meridian Plaza"), (PLAZA, CLINIC, "Clinic Row"),
                               (CLINIC, WAKE, "Wake Hall")]:
        here = r.actor.position
        for _ in range(5):
            r.advance()
        assert r.actor.position == here and not r.avatar.walking
        row = r.screen().splitlines()[-2]
        assert "Wake Hall" in row and "[.] walk" in row
        assert r.display.body["lesson"]["route"] == name
        r.go(".")
        assert r.avatar.walking and r.avatar.walking.title == name
        r.go(">")
        for _ in range(300):
            if not r.avatar.walking:
                break
            r.advance()
        assert not r.avatar.walking and r.actor.zone == zone and not r.avatar.travel
        assert "[.] walk" not in r.screen().splitlines()[-2]
        assert r.display.body["focus"]["label"] == name
        r.go("e")
        assert r.actor.zone == toward
    assert r.session.id not in r.manager.sim.bookmarks
    assert not (r.display.body.get("lesson") or {}).get("trip")
    assert not r.display.body["on_foot"]["mark"]


def test_a_trip_can_be_folded_away_on_the_pavement() -> None:
    r = first_crossing((80, 24))
    assert r.display.body["lesson"]["trip"]
    r.go("escape")
    assert r.session.id not in r.manager.sim.bookmarks and not r.display.body.get("lesson")
    r.go(".")
    assert r.display.body.get("directory") and not r.avatar.walking


def test_personal_directions_cannot_steal_a_mark_or_start_a_fight() -> None:
    r = first_crossing((80, 24), errand=True)
    assert r.display.body["lesson"]["route"] == "The Tin Halo"
    assert not r.display.body["lesson"].get("trip")
    for barrier in ({"objective": {"next_action": "Find your way"}},
                    {"lesson": {"text": "Test"}}, {"target": {"id": "test"}},
                    {"nearby": [{"relation": "!"}]}, {"boarding": "Clinic Row"}, {}):
        body = {"me": {}, **barrier}
        r.manager.sim.journey(r.session, r.avatar, body, Bookmark(WAKE if barrier else HUB))
        assert body == {"me": {}, **barrier}


def test_fake_row_stale_revision_and_unvisited_name_cannot_start_a_walk() -> None:
    r = Reader(CITY, PLAZA)
    r.avatar.seen_zones.update((ROW, PLAZA))
    r.go("m")
    r.go("down")
    assert "g" in [a["key"] for a in r.display.body["actions"]]
    for row, rev in [(BLOCK, r.display.revision), (ROW, -29)]:
        r.client.send(Frame("intent", {"name": "menu_select", "expected_revision": rev,
                                      "args": {"row": row, "key": "g", "x": 1, "y": 2}}))
        r.advance()
        assert not r.avatar.walking and r.display.kind == "menu"


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_a_number_finds_a_street_sign_but_does_not_take_a_step(size: tuple[int, int]) -> None:
    r = Reader(CITY, PLAZA, (66, 36), size=size)
    r.go("m")
    r.go("w")
    here = r.actor.position
    for key in ("1", "9", "2", "4"):
        r.go(key)
        r.advance()
        body = r.display.body
        assert body["cursor"] == int(key)-1
        assert body["plan"]["here"] == list(here)
        text = r.screen()
        assert "STREET SIGNS" in text and "@ here" in text and "Esc/B" in text
        assert text.count("@") >= 2  # One in the key, one on the plan.
        lines = text.splitlines()
        top = next(i+1 for i, line in enumerate(lines) if "STREET SIGNS" in line)
        edge = lines[top-1].index("@ here")
        end = next(i for i, line in enumerate(lines) if i >= top and body["plan"]["note"][:16] in line)
        pins = "".join(line[edge:] for line in lines[top:end])
        assert pins.count("@") == 1
        assert sorted(ch for ch in pins if ch.isdigit()) == list("123456789")
        prose = " ".join(line[1:-1] for line in lines[end:])
        assert body["plan"]["note"] in " ".join(prose.split())
        assert not r.avatar.walking and r.actor.position == here
    r.go("enter")
    assert r.avatar.walking and r.avatar.walking.title == "Central Tram Hub"


def test_sign_plans_are_static_public_ground_only() -> None:
    from karst41.server.world.on_foot import public_plan

    r = Reader(CITY, BLOCK, (71, 25))
    zone, view = r.game.core.world.zones[BLOCK], r.avatar.perception
    before = public_plan(view, zone)
    assert before and set("".join(before)) <= set(".#~ ")
    for y, row in enumerate(before):
        for x, ink in enumerate(row):
            if (x, y) not in view.public:
                assert ink == " "
            if (x, y) in view.ground_only:
                assert ink == "."
    assert zone.set_door("stairwell-c-parcel-hatch", True)
    view.directory = ()  # Even a new sheet cannot tell whether the latch is open.
    assert public_plan(view, zone) == before
    assert public_plan(view, r.game.core.world.zones[HUB]) == ()
