"""Read the same sheets and try a name through the real Display."""

from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.cells import CellBuffer
from karst41.door.doorinfo import DoorInfo
from karst41.door.client import presentation_on
from karst41.door.model import Display
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.records import record
from karst41.layout import compute
from karst41.server.protocol import Frame
from karst41.server.rules import character
from karst41.server.wake import Wake, cards
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


@pytest.mark.parametrize("tier", ["16", "256", "truecolor"])
@pytest.mark.parametrize(("width", "height"), [(80, 24), (80, 50), (100, 24), (120, 36), (132, 50)])
def test_card_terms_and_issued_numbers(info: DoorInfo, ward: ContentTree, tier: str,
                                       width: int, height: int) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect(width=width, height=height)
    model = Display(replace(info, width=width, height=height, color_depth=tier), presentation=presentation_on({}))
    terminal = FakeTerminal(width, height)
    game.step()
    assert game.core.characters.open_record(caller.session, "door")

    def read(now: float) -> str:
        game.step()
        for frame in game.frames_for(caller):
            model.receive(frame, now)
        terminal.write(model.render(now)[0])
        return terminal.screen_text()

    def press(key: str, now: float) -> None:
        for output in model.key(key, now):
            caller.send(output)

    for i, (slug, _) in enumerate(character.ARCHETYPES):
        if i:
            press("down", i)
        rows = read(i + .5).splitlines()
        first = next(row for row in rows if "Body on file" in row)
        left = first.index("No.")
        screen = " ".join(" ".join(row[left:-1] for row in rows).split())
        stats = character.attributes(slug)
        assert any(ward.starts[slug].origin in row for row in rows)
        assert f"Health {character.health_max(stats['vitals'])}" in screen
        assert f"Stamina {character.stamina_max(stats['nerve'], stats['frame'])}" in screen
        assert f"Carry {character.carry_kg(stats['frame']):g} kg" in screen
        assert f"Implant tolerance {character.tolerance(stats['vitals'], slug)}" in screen
        assert ward.text["wake-archetype-"+slug].body.strip() in screen
        assert any("Esc/B put the record down" in row for row in rows)
    press("enter", 5)
    screen = read(5.5)
    assert "OWNER" in screen and "Sablier Biomedical" in screen and "90 days" in screen
    assert "Leave blank for " in screen and "Name (Enter signs, Esc returns)" in screen
    assert "Operator" in screen and "2-24 display columns" in screen
    press("界", 6)
    press("a", 6)
    terminal.write(model.render(6.5)[0])
    assert "NAME 界a" in " ".join(terminal.screen_text().split())
    press("escape", 7)
    assert "Health" in read(7.5)
    press("enter", 8)
    read(8.5)
    press("Z", 9)
    press("enter", 9)
    screen = read(9.5)
    assert "Use 2-24" in screen and "OWNER" in screen
    assert game.core.characters.unread(caller.session.player_id)

    for cursor, card in enumerate(ward.wake_cards.values()):
        body = cards(ward, cursor, width, height, ask=True)
        assert body["recruiter"]["seal"] in ward.pictures
        model.receive(Frame("view", {"rev": 90+cursor, "kind": "menu", "body": body}), 10+cursor)
        terminal.write(model.render(10+cursor)[0])
        page = terminal.screen_text()
        assert "One card. No oath." in page and "Standing at least +10." in page
        assert card.name in page and "Ask about joining" in page and "Take no card" in page
        assert card.introduction and card.introduction.address in page and "P reads it" in page
        rect = model.layout.menu.detail
        detail = " ".join(row[rect.x:rect.right] for row in page.splitlines()[rect.y:rect.bottom])
        assert " ".join(body["detail"].split()) == " ".join(detail.split())


@pytest.mark.parametrize(("slug", "lesson", "line", "skipped"), [
    ("hardline", "first_hit", "free hand comes up", "knee clicks"),
    ("ghost", "jacked_in", "jack at your ear", "nurse's feet"),
    ("cantor", "", "Your teeth answer", "Your teeth answer"),
    ("operator", "drone_woke", "drone's reach", "Two fingers lift"),
])
def test_record_remembers_the_callers_own_practice(
    ward: ContentTree, slug: str, lesson: str, line: str, skipped: str,
) -> None:
    cursor = [name for name, _ in character.ARCHETYPES].index(slug)
    visitor = Wake(stage="record", serial=34, cursor=cursor)
    student = Wake(stage="record", serial=35, cursor=cursor, lessons={lesson: True} if lesson else {})
    resumed = Wake.restore(student.saved())
    assert resumed.stage == "hall"
    resumed.stage = "record"
    palette = Palette(asdict(ward.palette), "256")
    paint = Paint(palette)
    paint.pictures.sources = ward.pictures
    for w, h in ((80, 24), (80, 50), (100, 24), (101, 34), (120, 36), (132, 50)):
        area = compute(w, h).full_text_area
        for caller, expect in ((student, line), (visitor, skipped), (resumed, line)):
            buf = CellBuffer(w, h, palette.style())
            body = caller.body(ward, "Name界", w, h)["body"]
            data = body["record"]
            assert expect in data["echo"] and data["origin"] == ward.starts[slug].origin
            assert record(buf, body, area, paint)
            page = buf.screen_text()
            assert data["echo"] in page and data["origin"] in page
            assert all(name.title() in page for name, _ in character.ARCHETYPES)
            assert "Implant tolerance" in page and "Esc/B put the record down" in page
            assert buf.cells[-1][-1].glyph == " "
        art = paint.pictures.whole("record-" + slug, area.width - (44 if w < 99 else 48), area.height - 1)
        if w == 132:
            assert art and (art.width, art.height) == (54, 23)
        if w == 80:
            assert art and art.width == 32


def test_first_walk_inspection_and_registration_are_distinct(ward: ContentTree) -> None:
    from tests.character_helpers import act, place

    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    game.step(2)
    session = caller.session
    world = game.core.world.zones["vatside-wake-hall"]
    for i, position in enumerate(((3, 2), (5, 2), (7, 2), (9, 2), (11, 6)), 1):
        place(game, caller, world.id, position)
        focus = game.core.characters.sim.views[session.id].previous["body"]["focus"]
        assert focus["id"] == (f"decant-vat-{i}" if i < 5 else "vantongeren-desk")
        line = world.objects[focus["id"]].spec.params["look"]
        act(game, caller, Frame("key", {"k": "e", "t": 0}))
        assert any(line in entry["text"] for entry in session.log_ring), (position, list(session.log_ring)[-2:])
        assert not game.core.characters.menu_open(session)
        if i < 5:
            assert "already carry usable recovery supplies" in session.log_ring[-1]["text"]
    for position in ((34, 15), (35, 17), (37, 16)):
        place(game, caller, world.id, position)
        body = game.core.characters.sim.views[session.id].previous["body"]
        assert "read record" in body["focus"]["verb"]
        if position == (34, 15):
            assert body["jack_focus"]["id"] == "wake-terminal"
        act(game, caller, Frame("key", {"k": "e", "t": 0}))
        assert game.core.characters.wakes[session.id].stage == "record"
        act(game, caller, Frame("intent", {"name": "menu_close", "args": {}}))
        assert not game.core.characters.menu_open(session)
