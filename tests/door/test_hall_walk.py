"""The opening at the pace of the caller, including a long look at the ceiling."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.characters.test_s48c1b_lessons import approach, fight
from tests.harness import FakeClient, HeadlessServer
from tests.test_dialogue_runtime import press

HALL = "vatside-wake-hall"


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def view(game: HeadlessServer, client: FakeClient) -> dict[str, Any]:
    return game.core.characters.sim.views[client.session.id].previous["body"]


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (100, 30, "256"), (132, 50, "truecolor")])
def test_4_walk_at_your_own_pace(ward: ContentTree, info: DoorInfo, w: int, h: int, tier: str) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect(width=w, height=h)
    session = caller.session
    display = Display(replace(info, width=w, height=h, color_depth=tier), presentation=True)
    manager = game.core.characters

    def read(ticks: int = 2) -> str:
        game.step(ticks)
        now = game.clock.now_tick() * .1
        for frame in game.frames_for(caller):
            display.receive(frame, now)
        display.render(now)
        return " ".join(display.previous.screen_text().split())

    assert "FIRST STEPS" in read()
    floor = read(240)
    assert "FIRST STEPS" in floor and "↓ Cards" in floor and "→ Desk" in floor
    place(game, caller, HALL, (13, 5))
    press(game, caller, "e")
    assert "Who names us?" in read() and "Sablier terms" not in display.previous.screen_text()
    press(game, caller, "m")
    read()
    # Read the prose column only. A line break can have a face on its left.
    rows = display.previous.screen_text().splitlines()
    start, left = next((i, row.index("A pattern")) for i, row in enumerate(rows) if "A pattern" in row)
    answer = " ".join(" ".join(row[left:-1] for row in rows[start:start+6]).split())
    assert next(line.text for line in ward.dialogue["vantongeren"].lines if line.id == "ask-earlier") in answer
    press(game, caller, "j")
    assert not game.core.factions.menus and not game.commit_commerce()
    press(game, caller, "b")
    place(game, caller, HALL, (8, 10))
    assert view(game, caller)["street"]["scene"] == "scene-rack"
    press(game, caller, "e")
    assert "One card" in read()
    act(game, caller, Frame("intent", {"name": "menu_select", "args": {}}))
    assert "Halvard-Ostrom card" in read()
    assert manager.players[session.player_id].standing.get("halvard", 0) == 0
    press(game, caller, "e")
    assert "At naming, +10" in read()
    assert not manager.menu_open(session)
    place(game, caller, HALL, (34, 15))
    screen = read()
    assert view(game, caller)["street"]["scene"] == "scene-chair"
    assert "J practice" in screen
    assert view(game, caller)["jack_focus"]["id"] == "wake-terminal"
    assert sum(label == "Clinic Row" for _, _, label in view(game, caller)["street"]["labels"]) <= 1
    press(game, caller, "e")
    read()
    act(game, caller, Frame("intent", {"name": "menu_select", "args": {}}))
    assert "CARD Halvard-Ostrom / +10 standing" in read()
    assert manager.unread(session.player_id) and not manager.card_taken(session.user_id)


def test_4_the_last_shot_is_not_a_request_for_another_target(ward: ContentTree) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    game.step(2)
    approach(game, caller)
    assert view(game, caller)["street"]["scene"] == "scene-range"
    assert "PISTOL / LOAN" in view(game, caller)["street"]["direction"]
    fight(game, caller)
    game.step(20)
    for _ in range(10):
        press(game, caller, "f")
    lines = [line["text"] for line in caller.session.log_ring]
    assert not any("Select a visible target" in text for text in lines)
    assert game.core.characters.wakes[caller.session.id].lessons["drone"] == "done"


def test_4_ghost_can_tell_their_own_rig_from_the_hall_terminal(ward: ContentTree) -> None:
    from tests.character_helpers import create_in_the_opening

    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    create_in_the_opening(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    player.archetype = "ghost"
    place(game, caller, HALL, (33, 14))
    body = view(game, caller)
    assert body["jack_focus"]["id"] == player.id
    assert "J live city" in body["street"]["direction"]
    place(game, caller, HALL, (34, 15))
    body = view(game, caller)
    assert body["jack_focus"]["id"] == "wake-terminal"
    assert "J practice" in body["street"]["direction"]


def test_4_all_directions_fit_all_keymaps_on_the_smallest_call(ward: ContentTree) -> None:
    script = ward.scripts["wake-opening"]
    bad = replace(script.signs[0], lines=("x" * 21, "{missing_key}"),
                  region=replace(script.signs[0].region, x=-1))
    errors = str(validate(replace(ward, scripts={script.id: replace(script, signs=(bad,))})))
    assert "rectangle inside the hall" in errors
    assert "20 at most" in errors and "unknown key" in errors
