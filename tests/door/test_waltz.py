"""Game 5.5 and 13.4. A missed connection should be possible, even at Central."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.place_validation import validate_places
from karst41.door.cells import CellBuffer
from karst41.door.palette import Style
from karst41.door.present.crowd import foreground
from karst41.door.present.pictures import Pictures
from karst41.layout import Rect
from karst41.server.clock import TICK_HZ
from karst41.server.views.by_street import watch
from tests.presentation.test_tram_window import HUB, hold
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def after_bell(city: ContentTree, size: tuple[int, int] = (80, 24),
               pos: tuple[int, int] = (18, 27), late: bool = False) -> Reader:
    r = Reader(city, HUB, pos, size, residents=True)
    clock = r.game.clock
    bell = 90 * (int(clock.now_utc().timestamp()) // 90 + 1)
    if late:
        hold(r.game, bell)
    clock.advance(round((bell - 11 - clock.now_utc().timestamp()) * TICK_HZ))
    r.game.step(25 * TICK_HZ)
    r.game.commit_characters()
    r.game.commit_commerce()
    r.pump()
    return r


def hear(r: Reader, key: str) -> str:
    r.go(key)
    for _ in range(3):
        r.advance()
    # Read the speaker's column. The portrait spans several lines of dialogue.
    return " ".join(" ".join(row[35:-1].strip() for row in r.screen().splitlines()).split())


@pytest.mark.parametrize("join", [False, True])
def test_5_5_13_4_lend_a_beat_on_one_call_only(city: ContentTree, join: bool) -> None:
    r = after_bell(city, pos=(22, 26) if join else (19, 26))
    if join:
        assert "Why two clicks?" in hear(r, "e")
        assert "Our wedding waltz" in hear(r, "p")
        assert "Offer to keep time" in r.screen()
        assert "down on three" in hear(r, "k")
        assert r.player.progress["told"] == {"hub-collector": ["punch", "third"]}
    else:
        assert "Meet someone here?" in hear(r, "e")
        assert "on their horns" in hear(r, "m")
        assert "told" not in r.player.progress
    hear(r, "b")
    lines = set()
    for _ in range(12):
        r.game.step(TICK_HZ)
        r.pump()
        street = r.display.body["street"]
        line = street["glance"]
        assert line in r.screen()
        assert all(street["people"][a]["line"] == line for a in street["pair"]["members"])
        lines.add(line)
    assert len(lines) == 4
    assert any("Your heel" in line for line in lines) == join
    assert any("blue sleeve" in line for line in lines) != join
    r.game.step(4 * TICK_HZ)
    r.pump()
    # We are past the porter's departure but not the collector's.
    # Staying beside the porter keeps that worker within speaking reach.
    if not join:
        assert "pair" in r.display.body["street"]
        r.go("left")
        r.game.step(TICK_HZ)
        r.pump()
    assert "pair" not in r.display.body["street"]


def test_a_late_tram_keeps_the_porter_at_the_gate(city: ContentTree) -> None:
    r = after_bell(city, late=True)
    staff = r.manager.sim.world.zones[HUB].actors.values()
    assert next(a.position for a in staff if a.name == "Kestrel porter") == (22, 15)
    assert next(a.position for a in staff if a.name == "Fare collector") == (21, 25)
    for _ in range(7):
        assert "pair" not in r.display.body["street"]
        r.game.step(3 * TICK_HZ)
        r.pump()


@pytest.mark.parametrize("size,tier", [((80, 24), "16"), ((120, 36), "256"), ((132, 50), "truecolor")])
def test_both_dancers_must_be_in_sight_and_the_board_stays_clear(
        city: ContentTree, size: tuple[int, int], tier: str) -> None:
    r = after_bell(city, size)
    body = deepcopy(r.display.body)
    a, b = body["street"]["pair"]["members"]
    zone = r.manager.sim.world.zones[HUB]
    for direct, prior in (({b}, {}), ({a}, {}), ({a, b}, {"personal": True}), ({a, b}, {"scene": "near"})):
        result: dict[str, Any] = dict(prior)
        watch(city, zone, r.actor, 0, body["nearby"], result, direct)
        assert "pair" not in result
    book = Pictures(tier, city.pictures)
    area = Rect(0, 0, size[0]-25 if size[0] != 120 else 94, 6 if size[1] == 24 else 12)

    def cut(show: bool) -> list[Any]:
        view = deepcopy(body)
        if not show:
            del view["street"]["pair"]
        screen = CellBuffer(*size, Style())
        foreground(screen, book, HUB, view, area, False)
        return screen.cells

    alone, dancing = cut(False), cut(True)
    assert alone != dancing
    assert body["street"]["pair"]["pose"]["id"] not in book.sources
    picture = city.pictures[HUB]
    rows = picture.small if area.height == 6 else picture.rows
    text = picture.small_lettering if area.height == 6 else picture.lettering
    width = len(rows[0])
    left = max(0, area.width-width) // 2 - max(0, width-area.width) // 2
    for x, y, label, *_ in text:
        for i in range(len(label)):
            assert dancing[y][left+x+i] == alone[y][left+x+i]
    other = next(actor for actor in body["actors"] if actor["id"] == a)
    for key, value in (("x", -1), ("stance", "down"), ("relay", True)):
        old = other.copy()
        other[key] = value
        assert cut(True) == cut(False)
        other.clear()
        other.update(old)


def test_only_public_neighbours_and_a_private_exchange(city: ContentTree) -> None:
    look = city.looks[HUB]
    dance = look.meeting
    assert dance
    for wrong, match in (
            (replace(dance, second=dance.first), "neighbours"),
            (replace(dance, first=("Commuter", 20, 25)), "public stops"),
            (replace(dance, answer=("hub-collector", "glove", 0, "One.")), "personal reply"),
            (replace(dance, answer=("hub-collector", "third", 4, "One.")), "gesture"),
            (replace(dance, frames=(("bare\nline", dance.frames[0][1]),)), "safe cells"),
            (replace(dance, frames=(("One.", replace(dance.frames[0][1], small=())),)), "silhouettes")):
        bad = replace(city, looks={**city.looks, HUB: replace(look, meeting=wrong)})
        errors: list[str] = []
        validate_places(bad, lambda _, __, message: errors.append(message))
        assert any(match in error for error in errors)
