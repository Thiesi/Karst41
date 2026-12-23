"""Game 13.4. A look at a table can lead you to someone still on shift."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.place_validation import validate_places
from karst41.door.cells import CellBuffer, display_width
from karst41.door.present.pictures import Pictures
from karst41.door.present.street import Plan, pendants
from karst41.layout import Rect
from karst41.picture import from_wire
from karst41.server.players import Player
from karst41.server.protocol import Frame, encode
from karst41.server.views.looks import masked, street
from tests.character_helpers import place
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller
from tests.world.test_on_foot import Reader

HALO = "sodium-tin-halo"


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


TABLES = (
    (15, "watch", "-open", "Kestrel crew", "lift the chain", "Kestrel cuff", "w", "under", "ALL THE WAY"),
    (20, "days", "-rubbing", "Clause regular", "feel the notches", "Clause band", "c", "rubbing", "thumbprint"),
    (25, "ear", "-rail", "Unmoored runner", "try the wire", "UNMOORED", "t", "cup", "teeth"),
)


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_13_4_touch_a_table_find_the_person_and_come_back(
        city: ContentTree, w: int, h: int, tier: str) -> None:
    c = Caller(city, w, h, tier, HALO, presentation=True, start=(15, 14))
    g, client, d = c.game, c.client, c.display
    reader = g.core.characters.players[client.session.player_id]
    before = reader.chits_hand, dict(reader.standing), list(reader.inventory)
    for x, name, changed, owner, verb, clue, key, reply, echo in TABLES:
        place(g, client, HALO, (x, 14))
        first = play(c)
        scene = "scene-booth-" + name
        card = d.body["street"]
        assert d.body["focus"]["id"] == card["scene"] == scene
        assert list(from_wire(card["sheet"])) == [scene]
        assert scene not in city.pictures
        assert "[,] " + owner in first and "E " + verb in first
        assert clue in " ".join(play(c, "e", 3).replace("║", "").split())
        assert not any(reply in lines for lines in reader.progress.get("told", {}).values())
        play(c, ",", 3)
        assert d.observing == card["recognise"]
        play(c, ".", 3)
        for _ in range(52):
            if not c.avatar.walking:
                break
            c.tick(g.clock.now_tick() * .101)
        play(c)
        assert d.body["focus"]["label"] == owner
        play(c, "e", 4)
        assert d.kind == "menu" and any(a["key"] == key for a in d.body["actions"])
        play(c, key, 4)
        saved = Player.from_record(reader.record()).progress["told"]
        assert any(reply in lines for lines in saved.values())
        play(c, "b", 4)
        place(g, client, HALO, (x, 14))
        now = play(c)
        assert all(display_width(row) == w for row in now.splitlines())
        card = d.body["street"]
        assert d.body["focus"]["id"] == card["scene"] == scene + changed
        assert list(from_wire(card["sheet"])) == [scene + changed]
        assert "recognise" not in card and card["personal"]
        assert echo in play(c, "e", 3)
    assert (reader.chits_hand, reader.standing, reader.inventory) == before
    for key in "mw8":
        page = play(c, key, 3)
    assert "Back booths" in page and "One keeps Kestrel time" in page


def test_a_seat_with_no_company_and_a_private_look_through_the_slip(city: ContentTree) -> None:
    r = Reader(city, HALO, (25, 15))
    r.advance()
    assert "recognise" not in r.display.body["street"]
    look, zone = city.looks[HALO], city.zones[HALO]
    book = Pictures("256", city.pictures)
    previous = None
    for y, heard, expected in ((15, (), "ear"), (14, ("cup", "back"), "ear-rail"),
                                (15, ("cup", "back"), "sky"), (15, (), "ear")):
        card = street(look, zone, (25, y), False, [], [], {"halo-unmoored-runner": heard})
        scene = "scene-booth-" + expected
        assert card["scene"] == scene and set(from_wire(card["sheet"])) == {scene}
        # Round trip from the same immutable template, never a shared receipt.
        leaf = book.page(scene, card["sheet"])
        assert leaf is book.page(scene, deepcopy(card["sheet"]))
        assert leaf is not previous and scene not in book.sources
        assert leaf.get(scene, 12) is not None
        assert book.page(scene, {"garbage": {}}) is book
        previous = leaf
        assert len(encode(Frame("view", {"kind": "zone", "rev": 42, "body": {"street": card}}))) < 4096
    place(r.game, r.client, HALO, (25, 12))
    r.advance()
    assert "sheet" not in r.display.body["street"]
    assert "cutaways" not in r.display.body["looks"]


def test_a_whole_mark_or_none_of_it_and_only_within_the_plan(city: ContentTree) -> None:
    zone = city.zones[HALO]
    seen = {(x, 14) for x in range(13, 17)}
    view = 0, 0, 44, 22

    def inlay(known: set[tuple[int, int]], withheld: bool = False) -> list[str]:
        shown = masked(city, zone, known, known, viewport=view,
                       ground_only_at=lambda at: withheld and at == (14, 14))
        assert shown and "pendants" in shown
        return [mark["double"] for mark in shown["marks"] if "double" in mark]

    assert inlay(seen) == ["╙─·────╜"]
    assert inlay(seen - {(13, 14)}) == inlay(seen, True) == []


@pytest.mark.parametrize("height", (10, 13, 14, 25))
@pytest.mark.parametrize("field", ("tiles", "remembered", "charted"))
def test_a_footprint_name_or_arrow_owns_its_whole_row(
        city: ContentTree, height: int, field: str) -> None:
    from karst41.door.present.pictures import compose
    from karst41.place import CHARTED_GROUND

    lamps = city.looks[HALO].pendants
    assert lamps is not None
    art = compose(lamps, "256", False, False), compose(lamps, "256", True, False)
    plan = Plan(Rect(1, 2, 60, height), (1, 2), 2)
    row = [-1] * 30
    body: dict[str, Any] = {"viewport": {"w": 30}, field: [row]}
    row[12] = CHARTED_GROUND if field == "charted" else 0
    blank = CellBuffer(80, 50)

    def light() -> CellBuffer:
        target = CellBuffer(80, 50)
        target.put(6, 6, "→")
        target.put(48, 7, "界 Bell ─")
        pendants(target, body, plan, art)
        return target

    whole = light()
    assert whole.cells[6][:6] == blank.cells[6][:6] and whole.cells[6][7:13] == blank.cells[6][7:13]
    assert whole.cells[6][6].glyph == "→"
    assert "界 Bell ─" in whole.screen_text()
    assert whole.cells[2][1:13] != blank.cells[2][1:13]
    assert whole.cells[2][49:61] != blank.cells[2][49:61]
    assert whole.cells[2+height:] == blank.cells[2+height:]
    row[2] = row[12]  # Even one blank but disclosed tile denies this whole margin.
    partial = light()
    assert partial.cells[2][1:13] == blank.cells[2][1:13]
    assert partial.cells[2][49:61] == whole.cells[2][49:61]


def test_two_inks_and_their_owner_are_bounded_content(city: ContentTree) -> None:
    look = city.looks[HALO]
    item = next(o for o in look.observations if o.ask)
    mark = next(m for m in look.marks if m.double)
    lamp = look.pendants
    assert lamp is not None
    for change, match in (
            (dict(pendants=replace(lamp, small=())), "hanging lights"),
            (dict(cutaways=look.cutaways * 2), "distinct local scenes"),
            (dict(cutaways=(replace(look.cutaways[0], rows=()), *look.cutaways[1:])), "bounded drawing"),
            (dict(marks=(replace(mark, double="AB" * len(mark.text)),)), "wide inlay"),
            (dict(marks=(replace(mark, double="  " * len(mark.text)),)), "wide inlay"),
            (dict(marks=(replace(mark, double="■·" * len(mark.text)),)), "wide inlay"),
            (dict(observations=(replace(item, ask="absent"), *look.observations)), "public bystander"),
            (dict(observations=(replace(item, touch=("tap", "rail", "bad\nline")), *look.observations)),
             "table line"),
            (dict(observations=(replace(item, touch=None, ask=""), *look.observations)), "hidden behind"),
            (dict(observations=(replace(item, rect=None), *look.observations)), "a touch needs")):
        bad = replace(city, looks={**city.looks, HALO: replace(look, **change)})
        errors: list[str] = []
        validate_places(bad, lambda _, __, message: errors.append(message))
        assert any(match in error for error in errors), errors


def test_13_4_a_step_back_from_the_watch_keeps_the_people_in_place(city: ContentTree) -> None:
    """The room returns in one delta. Don't displace the face to repeat E."""
    c = Caller(city, 132, 50, "truecolor", HALO, presentation=True, start=(14, 13))
    assert c.display.previous is not None
    view = c.display.previous.screen_text()
    assert "E lift the chain" in view
    assert view.count("lift the chain") == 1
    assert c.display.body["street"]["scene"] == "scene-booth-watch"
    c.key("up", .2)
    sent = []
    for step in (3, 4, 5):
        c.tick(step / 10)
        if update := c.draw(step / 10):
            assert update["kind"] == "delta"
            sent.append(update["bytes"])
    assert c.avatar.actor.position == (14, 12)
    assert "sheet" not in c.display.body["street"]
    assert sent and max(sent) < 16 * 1024
